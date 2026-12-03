"""Encrypted local credentials and state for Mobvoi."""
import json
import re
import threading
from pathlib import Path
from cryptography.fernet import InvalidToken
from immich_config import ImmichConfig

lock = threading.RLock()

class MobvoiConfig(ImmichConfig):
    def __init__(self, data):
        self.path = Path(data)/'.mobvoi-config'
        self.key_path = Path(data)/'.mobvoi-key'
        self.value = {'account':'','token':'','auto':False,'validated':False,'last_attempt':0,'last_success':0,'connection_error':''}
        self.error = ''
        try:
            if self.path.is_symlink() or self.key_path.is_symlink(): raise ValueError()
            if self.path.exists():
                self.value = self.candidate(json.loads(self._cipher().decrypt(self.path.read_bytes())))
        except (ValueError, TypeError, OSError, InvalidToken):
            self.error = 'No se pudieron recuperar las credenciales de Mobvoi.'

    def candidate(self, body):
        if not isinstance(body, dict): raise ValueError('Configuración no válida')
        account = body.get('account','')
        token = body.get('token','')
        if token == '' and account == self.value['account']: token = self.value['token']
        if not isinstance(account,str) or not re.fullmatch(r'[0-9]{1,24}',account): raise ValueError('Identificador de cuenta no válido')
        if not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9._~-]{16,256}',token): raise ValueError('Formato del token no válido')
        return {'account':account,'token':token, 'auto':body.get('auto',False) is True,
                'validated':body.get('validated',False) is True,
                'last_attempt':body.get('last_attempt',0), 'last_success':body.get('last_success',0),
                'connection_error':body.get('connection_error','')}

    def save_credentials(self, body):
        new = self.candidate(body)
        if all(new[k]==self.value[k] for k in ('account','token')):
            new={**self.value,'auto':new['auto']}
        else:
            new.update(validated=False,last_attempt=0,last_success=0,connection_error='')
        return self.save(new)

    def update_state(self, **changes):
        return self.save({**self.value, **changes})

    def status(self):
        return {'account':self.value['account'], 'has_token':bool(self.value['token']), 'error':self.error or self.value.get('connection_error',''),
                'auto':self.value.get('auto',False),'validated':self.value.get('validated',False),
                'last_attempt':self.value.get('last_attempt',0),'last_success':self.value.get('last_success',0)}

    def unlink(self):
        self.path.unlink(missing_ok=True)
        self.key_path.unlink(missing_ok=True)
        self.value={'account':'','token':''}
        self.error=''
        return self.status()
