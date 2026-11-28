"""正式系统安全补充：复用原权限/会话测试，新增SQLi、存储XSS及异步CSRF。"""
from urllib.parse import quote
import pytest
from sqlalchemy import func,select
from app.models import Announcement,User,BookingRecord,ReviewInvitation
from app.domain.booking import Status
from app.services.booking import BookingService
from tests.mysql.test_stage04_web import web

pytestmark=pytest.mark.mysql


@pytest.mark.parametrize('payload',["' OR 1=1 --","' OR 'a'='a","admin'--"],ids=['or_numeric','or_string','comment'])
def test_system_sql_injection_is_literal_and_cannot_login(web,sessions,payload):
    before=None
    with sessions() as session:before=session.scalar(select(func.count()).select_from(User))
    response=web.get('/services?q='+quote(payload,safe=''))
    assert response.status_code==200 and 'service-card-art' not in response.text
    assert web.post('/auth/login',{'username':payload,'password':'Fixture123'}).status_code==400
    with web.client.session_transaction() as session:assert '_user_id' not in session
    with sessions() as session:assert session.scalar(select(func.count()).select_from(User))==before


def test_system_stored_xss_booking_review_and_announcement_escape(web,sessions,seeded):
    payload='<script>window.__system_xss=1</script>'
    web.login()
    response=web.booking(notes=payload);assert response.status_code==200
    booking_id=response.json['booking_id']
    page=web.get(f'/bookings/{booking_id}')
    assert '&lt;script&gt;' in page.text and payload not in page.text
    service=BookingService(sessions)
    service.transition(seeded['admin'],booking_id,Status.CONFIRMED,seeded['now'])
    service.transition(seeded['admin'],booking_id,Status.COMPLETED,seeded['start'])
    with sessions() as session:invitation_id=session.scalar(select(ReviewInvitation.id))
    assert web.post(f'/reviews/{invitation_id}',{'score':5,'content':payload}).status_code==302
    assert payload not in web.get('/reviews').text and '&lt;script&gt;' in web.get('/reviews').text
    web.logout();web.login(admin=True)
    assert web.post('/admin/announcements/new',{'title':'系统安全测试公告','content':payload,'published':'y'}).status_code==302
    with sessions() as session:announcement_id=session.scalar(select(Announcement.id))
    page=web.get(f'/announcements/{announcement_id}')
    assert payload not in page.text and '&lt;script&gt;' in page.text


def test_system_async_registration_csrf_tampering_does_not_write(web,sessions):
    values={'username':'security_user','password':'Security123!','confirm_password':'Security123!','email':'security@example.com','phone':'13700137000'}
    web.get('/auth/register')
    with sessions() as session:before=session.scalar(select(func.count()).select_from(User))
    response=web.client.post('/auth/register',data={**values,'csrf_token':'tampered-token'},headers={'Accept':'application/json','X-Requested-With':'XMLHttpRequest'})
    web.log('POST','/auth/register',response,csrf_supplied=True)
    assert response.status_code==400 and response.json['ok'] is False
    assert values['password'] not in response.text and 'tampered-token' not in response.text
    with sessions() as session:assert session.scalar(select(func.count()).select_from(User))==before
