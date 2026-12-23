# Extella with helpdesks and CRMs

[Extella](https://extella.ai) is an extensible software environment that connects AI models, software tools and devices into working systems. Its core lets you configure and change how each module runs, from document processing to controlling sensors and robots.

Five examples where a small model finds a checked program and runs it, instead of applying the rules itself:

| Folder | Task |
|---|---|
| [gorgias](gorgias/README.md) | Gorgias: return requests |
| [helpscout](helpscout/README.md) | Help Scout: subscription refunds |
| [pipedrive](pipedrive/README.md) | Pipedrive: pipeline check |
| [kommo](kommo/README.md) | Kommo: lead scoring |
| [zoho](zoho/README.md) | Zoho Books: matching bank transactions with invoices |

Try everything without any account, on synthetic data:

```bash
python make_data.py            # data and connection files
python mock_servers.py &       # local stand-ins for the five APIs
python check_programs.py       # the programs alone
python measure.py extella      # tokens and accuracy; needs an OpenRouter key in ~/.openrouter/api_key
```

`make_data.py` writes connection files to `~/.config/extella-examples/`. It stops if a real connection file is already there.
