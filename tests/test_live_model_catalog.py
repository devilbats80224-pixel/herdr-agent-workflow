from unittest import TestCase
from unittest.mock import patch
from fastapi.testclient import TestClient

from api_fastapi import app
import local_catalog

class LocalCatalog(TestCase):
    def test_auto_discovery_distinguishes_disk_running_and_cloud(self):
        def fixture(url, data=None, **_):
            if url.endswith('/api/tags'):
                return {'models':[
                    {'model':'chat:test','capabilities':['completion']},
                    {'model':'embed:test','capabilities':['embedding']},
                    {'model':'ghost:cloud','capabilities':['completion'],'remote_host':'cloud'},
                ]}
            if url.endswith('/api/ps'):
                return {'models':[{'model':'chat:test'}]}
            if url.endswith('/api/v1/models'):
                return {'models':[{'type':'embedding','format':'gguf','key':'local/embed',
                         'loaded_instances':[{'id':'embed-instance'}]}]}
            return {}
        with TestClient(app) as client, patch('local_catalog._json', side_effect=fixture), patch('local_catalog._ollama_disk',return_value={'chat:test':12,'embed:test':42}):
            response=client.get('/models/catalog')
            self.assertEqual(response.status_code,200)
            models={r['id']:r for r in response.json()['models']}
            self.assertEqual(models['ollama:chat:test']['state'],'available')
            self.assertEqual(models['ollama:embed:test']['state'],'installed')
            self.assertEqual(models['lmstudio:embed-instance']['kinds'],['embedding'])
            self.assertNotIn('ollama:ghost:cloud',models)
            self.assertIn('data-local-catalog',client.get('/models').text)

    def test_select_chat_and_send_only_to_that_ready_runtime(self):
        row=dict(id='ollama:chat:test',label='chat:test',provider='Ollama',kinds=['chat'],state='available')
        headers={'X-Demo-Local':'1'}
        with TestClient(app) as client, patch('local_catalog.discover',return_value=[row]), patch('local_catalog._json',return_value={'model':'chat:test','message':{'content':'本機回答'}}) as request, patch('model_settings.local_save') as save:
            body={'chat':'ollama:chat:test','embedding':'character'}
            self.assertEqual(client.post('/models/settings',headers=headers,json=body).status_code,200)
            save.assert_called_once_with(body)
            response=client.post('/models/chat',headers=headers,json={'question':'只回答本機','model':'ollama:chat:test'})
            self.assertEqual(response.json(),{'answer':'本機回答','model':'chat:test（Ollama 本機）','citations':[]})
            self.assertEqual(request.call_args.args[0],'http://127.0.0.1:11434/api/chat')
            self.assertEqual(client.post('/models/settings',headers=headers,json={'chat':'off','embedding':'ollama:chat:test'}).status_code,503)

    def test_not_loaded_or_identity_mismatch_cannot_fall_back(self):
        row=dict(id='ollama:chat:test',label='chat:test',provider='Ollama',kinds=['chat'],state='installed')
        with patch('local_catalog.discover',return_value=[row]), patch('local_catalog._json') as request:
            with self.assertRaisesRegex(ValueError,'local_model_unavailable'):
                local_catalog.call('chat',row['id'],{'messages':[]})
            request.assert_not_called()
            row['state']='available'
            request.return_value={'model':'someone-else'}
            with self.assertRaisesRegex(ValueError,'local_model_identity_mismatch'):
                local_catalog.call('chat',row['id'],{'messages':[]})
