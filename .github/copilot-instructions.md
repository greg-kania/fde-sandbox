Tech stack: Python 3.10


Coding conventions:
    - type hints in function signatures
    - small functions
    - conventiona
    - Before proposing architectural changes or answering "why" questions, read `docs/decisions.md`.
    
Forbidden patterns: 
    - no pandas
    - no modification config files withjout user approval
    - no secrets in code

How to run & verify (source .venv/bin/activate && pytest -v)

Session-opening protocol:
    - read CLAUDE.md
    - we build app
    - ready to go condition : pytest -v