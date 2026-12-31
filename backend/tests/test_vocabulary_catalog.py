import json
import unittest
import test_admin_api as fixtures
from app.api.admin_catalog import router as catalog_router
from app.api.admin_transfer import router as transfer_router
from app.api.admin_vocabulary import router as words_router
from app.api.vocabulary import router as learner_router
from app.core.security import create_access_token,get_password_hash
from app.models.vocabulary import VocabularyWord,VocabularyChapter
from app.models.word import WordProgress
from app.models.user import User


class CatalogTests(unittest.TestCase):
    setUpClass=classmethod(lambda cls:setattr(cls,'password_hash',get_password_hash('admin-test-password')))
    tearDown=fixtures.AdminApiTests.tearDown
    admin_headers=fixtures.AdminApiTests.admin_headers

    def setUp(self):
        fixtures.AdminApiTests.setUp(self)
        for router in (catalog_router,transfer_router,words_router,learner_router):self.client.app.include_router(router)
        self.admin=self.admin_headers()
        self.learner={'Authorization':'Bearer '+create_access_token({'sub':'1'})}

    def call(self,method,path,body=None):
        return getattr(self.client,method)('/api/admin/vocabulary'+path,headers=self.admin,**({'json':body} if body is not None else {}))

    def word(self,text='one',**kwargs):
        body={'source':'system','word':[text],'chapter_name':'A','group_name':'first','meaning':'meaning',**kwargs}
        response=self.call('post','',body)
        self.assertEqual(response.status_code,200,response.text)
        return response.json()['data']['id']

    def import_words(self,content,**kwargs):
        return self.call('post','/import',{'content':json.dumps(content),**kwargs})

    def test_chapter_rename_preserves_progress_and_delete_requires_confirmation(self):
        word_id=self.word()
        with self.sessions() as db:
            db.add(WordProgress(user_id=1,word_id=word_id,chapter_name='A'));db.commit()
            chapter_id=db.query(VocabularyChapter).one().id
        response=self.call('put',f'/chapters/{chapter_id}',{'source':'system','chapter_name':'B','label':'B label','audio':'b.mp3','sort_order':2})
        self.assertEqual(response.status_code,200,response.text)
        with self.sessions() as db:
            self.assertEqual(db.get(VocabularyWord,word_id).chapter_name,'B')
            self.assertEqual(db.query(WordProgress).one().chapter_name,'B')
        self.assertEqual(self.call('delete',f'/chapters/{chapter_id}').status_code,409)
        self.assertEqual(self.call('delete',f'/chapters/{chapter_id}?cascade=true').status_code,200)
        with self.sessions() as db:self.assertEqual(db.query(WordProgress).count(),0)

    def test_groups_rename_order_and_nonempty_delete(self):
        first=self.word('one',group_name='a');second=self.word('two',group_name='z')
        body={'source':'system','owner_id':0,'chapter_name':'A','old_group_name':'z','group_name':'first-now','sort_order':0}
        self.assertEqual(self.call('put','/groups',body).status_code,200)
        self.assertEqual(self.call('put','/groups',{'source':'system','owner_id':0,'chapter_name':'A','old_group_name':'a','group_name':'a','sort_order':10}).status_code,200)
        result=self.client.get('/api/vocabulary/words?chapter_name=A').json()
        self.assertEqual([w['id'] for w in result],[second,first])
        self.assertEqual(self.call('delete','/groups?source=system&chapter=A&group=first-now').status_code,409)
        self.assertEqual(self.call('delete','/groups?source=system&chapter=A&group=first-now&cascade=true').status_code,200)

    def test_preview_skip_overwrite_and_json_roundtrip(self):
        payload={'words':[{'source':'system','word':['test'],'chapter_name':'A','meaning':'old'}]}
        self.assertEqual(self.import_words(payload).json()['data']['created'],1)
        with self.sessions() as db:self.assertEqual(db.query(VocabularyWord).count(),0)
        self.assertEqual(self.import_words(payload,preview=False).status_code,200)
        self.assertEqual(self.import_words(payload,preview=False).json()['data']['skipped'],1)
        with self.sessions() as db:word_id=db.query(VocabularyWord).one().id
        payload['words'][0]['meaning']='new'
        self.assertEqual(self.import_words(payload,preview=False,overwrite=True).json()['data']['updated'],1)
        with self.sessions() as db:self.assertEqual(db.get(VocabularyWord,word_id).meaning,'new')
        exported=self.call('get','/export').json()
        self.assertEqual(self.import_words(exported,preview=False).json()['data']['skipped'],1)

    def test_invalid_import_is_atomic_and_static_js_is_data_only(self):
        response=self.import_words([{'word':['valid'],'chapter_name':'A'},{'word':[]}],preview=False)
        self.assertEqual(response.status_code,422)
        with self.sessions() as db:self.assertEqual(db.query(VocabularyWord).count(),0)
        data='const vocabulary = '+json.dumps({'A':{'label':'AA','audio':'a.mp3','words':[[{'word':['static'],'meaning':'m'}]]}})+'\nexport default vocabulary'
        response=self.call('post','/import',{'content':data,'format':'static-js','preview':False})
        self.assertEqual(response.status_code,200,response.text)
        with self.sessions() as db:self.assertEqual(db.query(VocabularyChapter).one().audio,'a.mp3')
        response=self.call('post','/import',{'content':'const vocabulary = (()=>1)(); export default vocabulary','format':'static-js'})
        self.assertEqual(response.status_code,422)

    def test_admin_private_maintenance_keeps_user_isolation_and_quota(self):
        with self.sessions() as db:
            db.add(User(id=2,username='other',email='other@example.com',password_hash=self.password_hash));db.commit()
        word_id=self.word('private',source='custom',user_id=2,chapter_name='private chapter')
        self.assertEqual(self.client.get('/api/vocabulary/words?chapter_name=private%20chapter',headers=self.learner).json(),[])
        quota=self.client.get('/api/vocabulary/maintenance-quota',headers=self.learner).json()
        self.assertEqual(quota['used'],0)
        other={'Authorization':'Bearer '+create_access_token({'sub':'2'})}
        directories=self.client.get('/api/vocabulary/chapter-details',headers=other).json()
        self.assertIn('private chapter',[c['chapter_name'] for c in directories])
        response=self.call('put',f'/{word_id}',{'source':'custom','user_id':1,'word':['private'],'chapter_name':'private chapter'})
        self.assertEqual(response.status_code,409)

    def test_auth_for_all_catalog_and_transfer_routes(self):
        for path in ('/chapters','/groups?source=system&chapter=A','/export'):
            self.assertEqual(self.client.get('/api/admin/vocabulary'+path,headers=self.learner).status_code,401)
        self.assertEqual(self.client.post('/api/admin/vocabulary/import',headers=self.learner,json={'content':'[]'}).status_code,401)
        self.assertEqual(self.client.post('/api/admin/vocabulary/batch-delete',headers=self.learner,json={'ids':[1]}).status_code,401)

    def test_raw_youdao_csv_and_empty_catalog_restore(self):
        raw={'pages':[{'response':{'data':{'itemList':[{'word':'raw','trans':'n. test'}]}}}]}
        result=self.import_words(raw,source='youdao',preview=False)
        self.assertEqual(result.status_code,200,result.text)
        csv='source,chapter_name,group_name,word,meaning\nsystem,A,first,csv,=formula\n'
        self.assertEqual(self.call('post','/import',{'content':csv,'format':'csv','preview':False}).status_code,200)
        response=self.call('get','/export?format=csv')
        self.assertIn("'=formula",response.text)
        self.assertEqual(self.import_words({'words':[],'chapters':[{'source':'system','chapter_name':'empty','label':'empty'}]},preview=False).status_code,200)

    def test_audio_traversal_and_batch_delete_cleanup(self):
        response=self.call('post','/chapters',{'source':'system','chapter_name':'bad','label':'bad','audio':'../outside.mp3'})
        self.assertEqual(response.status_code,422)
        ids=[self.word('one'),self.word('two')]
        self.assertEqual(self.call('post','/batch-delete',{'ids':ids}).status_code,200)
        with self.sessions() as db:self.assertEqual(db.query(VocabularyWord).count(),0)
