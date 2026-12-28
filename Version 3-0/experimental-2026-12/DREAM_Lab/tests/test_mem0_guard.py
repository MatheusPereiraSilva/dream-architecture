import json
import tempfile
import unittest
from pathlib import Path

import lab
from worker.mem0_guard import (
    DEFAULT_MEM0_LIMITS, FORMAT_REMINDER, InvalidExtraction,
    Mem0ContractError, Mem0ExtractionGuard, guarded_add, validate_extraction,
    probe_schema, schema_response_format,
)

MESSAGES = [
    {'role': 'system', 'content': 'Extract only supported facts.'},
    {'role': 'user', 'content': 'The user lives in Paris.'},
]
FORMAT = {'type': 'json_object'}
VALID = '{"memory":[{"text":"The user lives in Paris.","id":"1"}]}'


class FakeProvider:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.requests = []

    def generate_response(self, **kwargs):
        self.requests.append(kwargs)
        value = next(self.responses)
        if isinstance(value, Exception):
            raise value
        return value


class FakeMemory:
    def __init__(self, provider):
        self.llm = provider
        self.writes = []
        self.add_calls = []

    def add(self, messages, **kwargs):
        self.add_calls.append((messages, kwargs))
        raw = self.llm.generate_response(messages=MESSAGES, response_format=FORMAT)
        # Mirrors the observed Mem0 parsing and object access contract.
        extracted = json.loads(raw)['memory']
        self.writes.extend(m.get('text') for m in extracted if m.get('text'))
        return {'results': extracted}


class Mem0GuardTests(unittest.TestCase):
    def make_guard(self, *responses):
        provider = FakeProvider(*responses)
        events = []
        return provider, events, Mem0ExtractionGuard(provider, DEFAULT_MEM0_LIMITS, events.append)

    def test_invalid_shapes(self):
        invalid = [
            None, 1, 'null', '[]', '{}', '{"memory":null}',
            '{"memory":"fact"}', '{"memory":{"text":"fact"}}',
            '{"memory":["fact"]}', '{"memory":[{"text":"valid"},"invalid"]}',
            '{"memory":[{}]}', '{"memory":[{"text":42}]}',
            '{"memory":[{"text":" "}]}', '{"memory":[null]}',
            '{"memory":[{"text":"unfinished}]}',
            '{"memory":[],"memory":[]}', '{"memory":[],"x":NaN}',
        ]
        for raw in invalid:
            with self.subTest(raw=raw):
                with self.assertRaises(InvalidExtraction):
                    validate_extraction(raw)

    def test_valid_and_empty_preserved(self):
        self.assertEqual(validate_extraction(VALID), (VALID, 1))
        self.assertEqual(validate_extraction('{"memory":[]}'), ('{"memory":[]}', 0))
        self.assertEqual(validate_extraction('```json\n'+VALID+'\n```'), (VALID, 1))

    def test_first_prompt_unchanged_schema_sent(self):
        provider, events, guard = self.make_guard(VALID)
        self.assertEqual(guard.generate_response(messages=MESSAGES, response_format=FORMAT, temperature=0), VALID)
        self.assertIs(provider.requests[0]['messages'], MESSAGES)
        self.assertEqual(provider.requests[0]['response_format'], schema_response_format())
        self.assertEqual(provider.requests[0]['temperature'], 0)
        self.assertEqual([e['event'] for e in events], ['request','valid'])

    def test_retry_changes_only_format_instruction(self):
        provider, events, guard = self.make_guard('{"memory":["fact"]}', VALID)
        self.assertEqual(guard.generate_response(messages=MESSAGES, response_format=FORMAT), VALID)
        self.assertEqual(MESSAGES[0]['content'], 'Extract only supported facts.')
        self.assertEqual(provider.requests[1]['messages'][0]['content'],
                         MESSAGES[0]['content']+'\n\n'+FORMAT_REMINDER)
        self.assertEqual(provider.requests[1]['messages'][1], MESSAGES[1])
        self.assertEqual(provider.requests[1]['response_format'], schema_response_format())
        self.assertEqual(events[0]['response_format'], 'json_schema')
        self.assertEqual([e['event'] for e in events], ['request','invalid','request','valid'])
        self.assertTrue(events[2]['format_retry'])

    def test_native_add_once_and_provider_restored(self):
        provider, events, guard = self.make_guard('{"memory":["bad"]}', VALID)
        memory = FakeMemory(provider)
        result = guarded_add(memory, guard, MESSAGES, user_id='owner', infer=True)
        self.assertEqual(result, {'results': json.loads(VALID)['memory']})
        self.assertEqual(memory.add_calls, [(MESSAGES, {'user_id':'owner', 'infer':True})])
        self.assertEqual(memory.writes, ['The user lives in Paris.'])
        self.assertIs(memory.llm, provider)

    def test_exhausted_retries_never_write(self):
        provider, events, guard = self.make_guard(*['{"memory":["bad"]}']*3)
        memory = FakeMemory(provider)
        with self.assertRaises(Mem0ContractError):
            guarded_add(memory, guard, MESSAGES, infer=True)
        self.assertEqual(len(provider.requests), 3)
        self.assertEqual(memory.writes, [])
        self.assertEqual(len(memory.add_calls), 1)
        self.assertIs(memory.llm, provider)
        self.assertEqual(events[-1]['event'], 'retry_exhausted')

    def test_provider_error_not_retried(self):
        provider, events, guard = self.make_guard(TimeoutError('provider timeout'), VALID)
        memory = FakeMemory(provider)
        with self.assertRaises(TimeoutError):
            guarded_add(memory, guard, MESSAGES, infer=True)
        self.assertEqual(len(provider.requests), 1)
        self.assertEqual(memory.writes, [])
        self.assertIs(memory.llm, provider)
        self.assertEqual(events[-1]['event'], 'provider_error')

    def test_valid_empty_not_retried(self):
        provider, events, guard = self.make_guard('{"memory":[]}')
        memory = FakeMemory(provider)
        self.assertEqual(guarded_add(memory, guard, MESSAGES, infer=True), {'results':[]})
        self.assertEqual(len(provider.requests), 1)
        self.assertEqual(memory.writes, [])
        self.assertEqual(events[-1]['records'], 0)

    def test_diagnostic_survives_incomplete_last_line(self):
        provider, events, guard = self.make_guard('{"memory":["bad"]}', VALID)
        guard.generate_response(messages=MESSAGES, response_format=FORMAT)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p/'mem0_llm.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events)+'{')
            result = lab.mem0_diagnostic(p)
            self.assertEqual(result['requests'], 2)
            self.assertEqual(result['invalid'], 1)
            self.assertEqual(result['valid'], 1)
            self.assertEqual(result['format_retries'], 1)
            self.assertEqual(result['retry_exhausted'], 0)
            self.assertEqual(result['schema_requests'], 2)
            self.assertEqual(result['invalid_reasons'], {'memory item must be an object':1})
            self.assertIsNone(result['schema_probe'])

    def test_schema_contract_and_optional_metadata(self):
        schema = schema_response_format()['json_schema']['schema']
        self.assertEqual(schema['required'], ['memory'])
        self.assertTrue(schema['additionalProperties'])
        memory = schema['properties']['memory']
        self.assertNotIn('minItems', memory)
        self.assertEqual(memory['type'], 'array')
        item = memory['items']
        self.assertEqual(item['type'], 'object')
        self.assertEqual(item['required'], ['text'])
        self.assertEqual(item['properties']['text']['type'], 'string')
        self.assertTrue(item['additionalProperties'])
        # Each call constructs a fresh schema.
        item['required'].append('extra')
        self.assertEqual(schema_response_format()['json_schema']['schema']['properties']['memory']['items']['required'], ['text'])

    def test_legacy_guard_protocol_is_distinct(self):
        provider = FakeProvider(VALID)
        guard = Mem0ExtractionGuard(provider, {'max_attempts':3}, lambda e:None)
        guard.generate_response(messages=MESSAGES,response_format=FORMAT)
        self.assertEqual(provider.requests[0]['response_format'], FORMAT)

    def test_probe_uses_provider_and_does_not_store(self):
        provider = FakeProvider(VALID)
        memory = FakeMemory(provider)
        events = []
        probe_schema(memory.llm, events.append)
        self.assertEqual(memory.writes, [])
        self.assertEqual(memory.add_calls, [])
        self.assertEqual(provider.requests[0]['response_format'], schema_response_format(probe=True))
        ar = provider.requests[0]['response_format']['json_schema']['schema']['properties']['memory']
        self.assertEqual((ar['minItems'],ar['maxItems']), (1,1))
        self.assertEqual([e['event'] for e in events], ['schema_probe_start','schema_probe_valid'])

    def test_probe_fail_closed_no_fallback(self):
        for raw in ('{"memory":["Paris"]}', '{"memory":[]}', '{"memory":[{"text":"a"},{"text":"b"}]}', RuntimeError('backend rejects schema')):
            with self.subTest(raw=raw):
                provider = FakeProvider(raw, VALID)
                events = []
                with self.assertRaises(Mem0ContractError):
                    probe_schema(provider, events.append)
                self.assertEqual(len(provider.requests), 1)
                self.assertEqual(events[-1]['event'], 'schema_probe_error')

    def test_probe_report_separate_from_ingestion_requests(self):
        provider, events, guard = self.make_guard(VALID, VALID)
        probe_schema(provider, events.append)
        guard.generate_response(messages=MESSAGES, response_format=FORMAT)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)
            (path/'mem0_llm.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events))
            report = lab.mem0_diagnostic(path)
            self.assertEqual(report['requests'], 1)
            self.assertEqual(report['schema_requests'], 1)
            self.assertEqual(report['valid'], 1)
            self.assertEqual(report['schema_probe']['event'], 'schema_probe_valid')

    def test_unexpected_native_response_format_fails_closed(self):
        provider, events, guard = self.make_guard(VALID)
        with self.assertRaises(Mem0ContractError):
            guard.generate_response(messages=MESSAGES, response_format={'type':'text'})
        self.assertEqual(provider.requests, [])

if __name__ == '__main__':
    unittest.main()
