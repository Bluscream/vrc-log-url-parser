from src.web.rules import load_rule
from pathlib import Path

rule = load_rule('zigg0r.github.io', Path('src/web/rules'))
print('Rule loaded:', rule is not None)

if rule:
    # Read actual file content
    with open('www/zigg0r.github.io/Stingloading/textdocuments/patreons.txt', 'r', encoding='utf-8') as f:
        test_content = f.read()
    
    result = rule.process(test_content, ['Bluscream', 'User2'], [], 'append')
    print('\n=== RESULT (last 15 lines) ===')
    print('\n'.join(result.split('\n')[-15:]))

