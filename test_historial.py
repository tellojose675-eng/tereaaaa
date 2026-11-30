import sys
sys.path.insert(0, '.')
from app import app
c = app.test_client()

# Test chat guarda historial
r1 = c.post('/api/chat', json={'agent':'agente1','message':'hola','session_id':'test-hist-001'})
r2 = c.post('/api/chat', json={'agent':'agente1','message':'que productos tienen','session_id':'test-hist-001'})

# Test sessions
rs = c.get('/api/sessions?agent=agente1')
sessions = rs.get_json()['sessions']
found = any(s['session_id'] == 'test-hist-001' for s in sessions)

# Test history
rh = c.get('/api/history?agent=agente1&session_id=test-hist-001')
msgs = rh.get_json()['messages']

print('Chat r1:', r1.get_json()['reply'][:70])
print('Chat r2:', r2.get_json()['reply'][:70])
print('Sessions encontradas:', len(sessions), '| test-hist-001 en lista:', found)
print('Mensajes en historial:', len(msgs))
for m in msgs:
    print(' ', m['rol'].upper(), '-', m['mensaje'][:55])
