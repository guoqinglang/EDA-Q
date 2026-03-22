import json

for label, path in [
    ('1bit', r'E:\work\bit_test\1bit_test\output\1bit_V2_01redo2.json'),
    ('20bit', r'E:\work\bit_test\20bits_test\CT20QV2_01.json'),
]:
    f = open(path, 'r')
    data = json.load(f); f.close()
    routes = []
    for name, params in data.items():
        if 'pin_inputs' in params:
            pi = params['pin_inputs']
            s = pi.get('start_pin', {})
            e = pi.get('end_pin', {})
            routes.append((name, s.get('component','?'), s.get('pin','?'),
                          e.get('component','?'), e.get('pin','?')))
    print(f'\n{label} routes: {len(routes)}')
    for name, sc, sp, ec, ep in routes[:20]:
        print(f'  {name}: {sc}.{sp} -> {ec}.{ep}')
    if len(routes) > 20:
        print(f'  ... {len(routes)-20} more')
