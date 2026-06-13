import bcrypt
h = '$2b$12$U2Bh.QOfgIjxaz/WYcrJLuXAVGUFzomcn9cqCVibLM0aSxeo1nR4q'
pw = '001100Memo@'
print('Hash:', repr(h))
print('Password:', repr(pw))
result = bcrypt.checkpw(pw.encode('utf-8'), h.encode('utf-8'))
print('Result:', result)
