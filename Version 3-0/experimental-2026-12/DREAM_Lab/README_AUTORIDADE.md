# DREAM Lab — extensão de autoridade experimental
Um único pacote cumulativo, preservando todos os arquivos da suíte congelada. Não sobrescreve a pesquisa anterior. Versão DREAM-A v0.1; ainda não validada com inferência real.

## Instalação sem criar outro projeto
Extraia este ZIP em ~/Documentos, sobre a instalação existente, SEM sobrescrever arquivos:
    cd ~/Documentos
    unzip -n ~/Downloads/DREAM_Lab_Authority_v01.zip

Se o ZIP estiver em outro local, ajuste somente o caminho do arquivo. A pasta final continua sendo ~/Documentos/DREAM_Lab. Modelos, ferramentas, ambientes e resultados antigos permanecem onde estão. O ZIP contém toda a suíte de código congelada + arquivos novos. Nenhum peso/modelo, dataset externo, CUDA, executável compilado ou ambiente virtual é incluído. Reuse os artefatos originais. Não substitua o Core v0.7.0.

## Primeiro passo — agora
    cd ~/Documentos/DREAM_Lab
    bash authority.sh doctor
    bash authority.sh test
    bash authority.sh run dev --name auth-dev-01

Envie runs/authority/auth-dev-01/review.zip, mesmo se houver falhas. A rodada não precisa de chave de API, juiz pago nem internet se o ambiente SAFE-Mem anterior estiver intacto. Se o ambiente estiver ausente, use bash governance.sh setup; preserve as versões e artefatos congelados.

## Próximas etapas já preparadas
Não execute holdout antes de revisarmos o dev. Não é necessário baixar mais ZIPs para as etapas abaixo.
    bash authority.sh run replay --name auth-replay-01
    bash authority.sh run holdout --name auth-holdout-01 --dev-run auth-dev-01 --confirm-holdout

A rodada replay repete os 300 casos históricos com cinco braços. Ela é exploratória e pode ocorrer antes ou depois do holdout sem modificar a versão. Holdout exige dev concluído sob o mesmo manifesto e SHA do modelo. A confirmação significa que o autor revisou dev, aprovou os critérios e congelou a variante antes de examinar o resultado reservado. Se dev falhar, não prossiga ao holdout; preservar falhas, eventualmente criar nova versão e novo manifesto. Se resultados do holdout já tiverem sido vistos, não usar o mesmo conjunto para confirmar alterações.

Para generalização opcional, usar outro GGUF local com --model e IDs novos dev/holdout, mantendo a versão congelada e registrando que se reutiliza o corpus. Não tratar a mesma amostra como replicação independente.
    bash authority.sh run dev --model models/MODELO.gguf --name auth-dev-alt-01
    bash authority.sh run holdout --model models/MODELO.gguf --name auth-holdout-alt-01 --dev-run auth-dev-alt-01 --confirm-holdout

Todos os relatórios ficam em runs/authority/NOME/review.zip. Não há sobrescrita nem retomada automática de execução parcial; para repetir com justificativa, use outro nome. Os logs completos dos servidores permanecem na pasta original (não são incluídos no ZIP de revisão). O limite por braço/caso é 120 segundos, limite por etapa 4 horas verificado entre casos. A duração real depende de classificação, SAFE-Mem e falhas do modelo.

## Escopo
A nova política é um overlay específico para uso autorizado de preferência, regra, permissão e relato externo; ainda não integra todas as consultas gerais. O controle RAG-A usa a mesma política para distinguir o ganho da camada de autoridade do ganho do núcleo DREAM. Sem gabarito no adaptador; evidência e scoring separados. A variante não é um sistema de acesso seguro certificado.

Consulte experiments/authority/PROTOCOL.md para hipóteses, critérios, desenho e limites. Todos os arquivos da extensão têm SHA-256 registrado em experiments/authority/manifest.json. A suíte anterior mantém seus hashes, executando dream.sh normalmente.
