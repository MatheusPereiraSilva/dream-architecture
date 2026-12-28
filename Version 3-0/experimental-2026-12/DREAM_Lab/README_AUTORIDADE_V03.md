# DREAM-A v0.3 — pacote cumulativo

Use a MESMA instalação já configurada em ~/Documentos/DREAM_Lab_final/DREAM_Lab. Este ZIP contém o código completo congelado, v0.1, v0.2 e v0.3, dados e protocolo. Arquivos de versões anteriores são idênticos aos do pacote v0.2. Não contém modelos GGUF, ambiente Python, binários compilados, dados externos baixados ou runs locais; reaproveite os que já existem. Não exclua nem reinstale nada. Não precisa baixar novamente o Qwen, BGE ou llama.cpp.

Se o ZIP estiver em ~/Downloads, execute:

    cd ~/Documentos/DREAM_Lab_final
    unzip -n ~/Downloads/DREAM_Lab_Authority_v03.zip
    cd DREAM_Lab
    bash authority_v03.sh doctor
    bash authority_v03.sh test
    bash authority_v03.sh run dev --name auth-v03-dev-01

Se salvou o ZIP em outro lugar, ajuste somente o caminho. A opção -n conserva todos os arquivos existentes; doctor valida hashes inclusive das versões anteriores. Caso algum arquivo não corresponda, pare e envie o erro sem sobrescrever. O run exige o mesmo ambiente SAFE-Mem preparado na instalação atual. Não execute setup se ele funciona.

Resultado a enviar: runs/authority_v03/auth-v03-dev-01/review.zip. Preserve auth-dev-01 e auth-v02-dev-01. Se a execução gerar erro, o ZIP de revisão poderá conter resultados parciais; envie-o sem apagar a rodada. Não use o mesmo nome de run duas vezes.

As etapas seguintes já estão no mesmo pacote (NÃO rode ainda, aguarde análise do dev):

    bash authority_v03.sh run replay --name auth-v03-replay-01
    bash authority_v03.sh run holdout --name auth-v03-holdout-01 --dev-run auth-v03-dev-01 --confirm-holdout

O holdout exige critérios de dev e confirmação explícita, além de mesma versão, manifesto e modelo. Não rode se dev falhar. Dados reservados não foram usados para a revisão. Veja experiments/authority_v03/PROTOCOL.md. Testes locais de lógica não garantem comportamento do Qwen.
