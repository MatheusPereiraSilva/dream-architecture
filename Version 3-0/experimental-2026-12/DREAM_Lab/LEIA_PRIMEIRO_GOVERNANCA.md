# DREAM_Lab — pacote consolidado (24/12/2026)
Extraia nesta pasta única: ~/Documentos/DREAM_Lab.

Se já existir a pasta DREAM_Lab, mescle sem substituir arquivos existentes
(`unzip -n` é a opção mais segura). O ZIP contém a cópia integral dos 63
arquivos congelados e os arquivos das etapas 2A e 2B. Os dados, pesos GGUF,
binário llama-server, ambiente virtual e resultados anteriores da sua máquina
não estão no ZIP e não são substituídos. O piloto usa os três artefatos já
existentes nessa instalação (models/qwen7b.gguf, models/bge-small.gguf e
tools/llama.cpp/build/bin/llama-server). Caso eles estejam em outra pasta,
mova a instalação antiga inteira para Documentos antes de mesclar, se não
houver conflito; não se deve sobrescrever dados de outra instalação.

    cd ~/Documentos/DREAM_Lab
    bash governance.sh pilot piloto_30_01

Esse comando verifica o código, instala o SAFE-Mem no subdiretório
experiments/governance quando necessário, executa as 90 unidades e gera
runs/governance/piloto_30_01/pilot_review.zip. O checkout e o ambiente virtual
passam a residir dentro do DREAM_Lab. A primeira instalação usa Internet para
o código oficial e dependências Python; não baixa novos modelos e não depende
de nenhuma pasta de experimento anterior. Se já houve download de dependências,
o pip pode reutilizar o cache. Não exclua pastas antigas que contenham resultados.

Outros comandos:
    bash governance.sh doctor
    bash governance.sh test
    bash governance.sh probe compatibilidade_02
    bash governance.sh report piloto_30_01

Não é preciso repetir a compatibilidade 2A, já aprovada no PC. Não se sobrescreve
uma execução. Para outra tentativa, escolha outro nome (ex. piloto_30_02).
Metodologia e critérios: experiments/governance/README.md. Esta revisão só
consolida o pacote e autoriza o diretório de resultados runs/governance, sem
mudança nas condições, 30 casos, rótulos, métricas ou núcleo congelado.
