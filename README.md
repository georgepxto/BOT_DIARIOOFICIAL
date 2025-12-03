# 🤖 Bot do Diário Oficial do Piauí

Bot do Telegram que monitora o [Diário Oficial do Piauí](https://www.diario.pi.gov.br/doe/busca) e envia notificações quando encontra palavras-chave específicas.

---

## 📋 O que o bot faz?

- ✅ Pesquisa automaticamente todos os dias às **12:00 (horário de Brasília)**
- ✅ Busca por palavras-chave que você definir
- ✅ Baixa os PDFs encontrados
- ✅ Destaca as palavras encontradas no PDF
- ✅ Envia o PDF pelo Telegram

---

## 🚀 Como instalar (Passo a Passo)

### 1️⃣ Instalar o Python

1. Acesse: https://www.python.org/downloads/
2. Baixe e instale o Python
3. **IMPORTANTE:** Marque a opção ✅ **"Add Python to PATH"** durante a instalação

### 2️⃣ Configurar o Bot

1. Copie a pasta `botdiario` para o computador
2. Dê **duplo clique** em `configurar.bat`
3. Aguarde a instalação das dependências

### 3️⃣ Iniciar o Bot

- Dê **duplo clique** em `diario_bot.bat`

---

## 🔄 Iniciar automaticamente com o Windows

Para o bot iniciar sozinho quando ligar o computador:

1. Pressione `Win + R` no teclado
2. Digite `shell:startup` e pressione Enter
3. Copie o arquivo `diario_bot.bat` para a pasta que abriu
4. Pronto! O bot iniciará automaticamente

---

## 📱 Comandos do Telegram

Depois que o bot estiver rodando, abra o Telegram e use estes comandos:

| Comando            | O que faz                                            |
| ------------------ | ---------------------------------------------------- |
| `/start`           | Inicia o bot e se inscreve para receber notificações |
| `/help`            | Mostra todos os comandos disponíveis                 |
| `/buscar`          | Faz uma busca manual agora                           |
| `/pesquisar termo` | Pesquisa um termo específico                         |
| `/adicionar termo` | Adiciona uma palavra-chave permanente                |
| `/remover termo`   | Remove uma palavra-chave                             |
| `/listar`          | Lista todas as palavras-chave                        |

### Exemplos:

```
/pesquisar Prefeitura de Teresina
/adicionar Minha Empresa LTDA
/remover Empresa Antiga
```

---

## 📁 Arquivos do Bot

| Arquivo                | Descrição                                        |
| ---------------------- | ------------------------------------------------ |
| `diario_bot.bat`       | Inicia o bot                                     |
| `configurar.bat`       | Instala as dependências                          |
| `keywords.txt`         | Lista de palavras-chave (criado automaticamente) |
| `subscribers.txt`      | Lista de usuários inscritos                      |
| `notified_history.txt` | Histórico de notificações enviadas               |

---

## ⚙️ Configurações

### Alterar o Token do Bot

Se você quiser usar seu próprio bot do Telegram:

1. Fale com o [@BotFather](https://t.me/BotFather) no Telegram
2. Crie um novo bot com `/newbot`
3. Copie o token que ele fornecer
4. Abra o arquivo `config.py` e substitua o token

### Alterar horário da pesquisa automática

Abra o arquivo `main.py` e procure por:

```python
noon_brasilia = time(hour=12, minute=0, second=0, tzinfo=brasilia_tz)
```

Altere o `hour=12` para o horário desejado (0-23).

---

## ❓ Problemas Comuns

### "Python não encontrado"

- Reinstale o Python marcando a opção "Add Python to PATH"

### Bot não envia mensagens

- Verifique se você enviou `/start` para o bot no Telegram
- Verifique se o bot está rodando (janela preta aberta)

### Pesquisa demora muito

- Normal! O site do Diário Oficial pode ser lento
- Cada palavra-chave leva cerca de 20-30 segundos

---

## 📞 Suporte

Se tiver problemas, verifique se:

1. O Python está instalado corretamente
2. As dependências foram instaladas (rode `configurar.bat` novamente)
3. O computador tem acesso à internet
4. O bot está rodando (janela preta aberta)

---

**Desenvolvido para monitorar publicações do Diário Oficial do Piauí** 📰
