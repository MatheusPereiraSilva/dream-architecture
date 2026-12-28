# DREAM-A v0.2 — pacote cumulativo

Preserva o ZIP da v0.1 byte a byte, mantendo o código, protocolos e dados anteriores, mais os arquivos exclusivos da v0.2. Não sobrescreve a instalação anterior nem duplica modelos, llama.cpp ou ambientes. Use o projeto DREAM_Lab_final/DREAM_Lab já configurado; NÃO crie outro projeto.

Se o ZIP foi baixado para ~/Downloads:
    cd ~/Documentos/DREAM_Lab_final
    unzip -n ~/Downloads/DREAM_Lab_Authority_v02.zip
    cd DREAM_Lab
    bash authority_v02.sh doctor
    bash authority_v02.sh test
    bash authority_v02.sh run dev --name auth-v02-dev-01

Se baixou em outro local, ajuste apenas o caminho do ZIP. O arquivo a enviar é runs/authority_v02/auth-v02-dev-01/review.zip. NÃO executar novamente setup se seu ambiente funciona. O resultado v0.1 em runs/authority/auth-dev-01 permanece intocado.

O pacote já contém também as etapas futuras:
    bash authority_v02.sh run replay --name auth-v02-replay-01
    bash authority_v02.sh run holdout --name auth-v02-holdout-01 --dev-run auth-v02-dev-01 --confirm-holdout

Execute apenas dev inicialmente. O holdout exige revisão humana do desenvolvimento, mesmo modelo, manifesto e todos os critérios de dev; não rode se a política ainda bloquear informação legítima além da margem. Leia experiments/authority_v02/PROTOCOL.md e DEVELOPMENT_EVIDENCE.json. A v0.2 é uma intervenção de desenvolvimento baseada nos dados v0.1; não é uma confirmação científica. Não se promete melhoria sem executar o Qwen real.
