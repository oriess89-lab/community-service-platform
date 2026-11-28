"""人工验收补充的HTTP/安全/排序测试，复用真实测试库与原Web夹具。"""
import re
from datetime import timedelta

import pytest
from sqlalchemy import func, select
from werkzeug.security import check_password_hash

from app.models import BookingSlot, User
from tests.mysql.test_stage04_web import web

pytestmark = pytest.mark.mysql
DATA = {"username":"uat_resident","password":"KeepThis123!","confirm_password":"KeepThis123!","email":"uat_resident@example.com","phone":"13700137000"}
HEADERS = {"Accept":"application/json","X-Requested-With":"XMLHttpRequest"}


def test_registration_async_success_hash_and_no_secret_echo(web, sessions):
    response = web.post('/auth/register', {**DATA,"role":"admin"}, headers=HEADERS)
    assert response.status_code == 200 and response.json == {"ok":True,"redirect":"/auth/login"}
    assert DATA['password'] not in response.text
    with web.client.session_transaction() as session:
        assert DATA['password'] not in repr(dict(session))
    with sessions() as session:
        row = session.scalar(select(User).where(User.username==DATA['username']))
        assert row.role=='user' and check_password_hash(row.password_hash, DATA['password'])


@pytest.mark.parametrize('changes', [{'username':'ab'},{'password':'abcdefgh','confirm_password':'abcdefgh'},{'confirm_password':'different123'}, {'phone':'123'},{'email':'bad'}])
def test_async_invalid_inputs_rejected_without_password_echo(web, sessions, changes):
    response=web.post('/auth/register', DATA|changes, headers=HEADERS)
    assert response.status_code==400 and response.json['ok'] is False and response.json['errors']
    assert DATA['password'] not in response.text and 'abcdefgh' not in response.text
    with sessions() as session:
        assert session.scalar(select(func.count()).select_from(User).where(User.username=='uat_resident'))==0


def test_registration_duplicate_csrf_and_html_fallback(web, sessions):
    assert web.post('/auth/register', DATA, headers=HEADERS).status_code==200
    response=web.post('/auth/register', DATA, headers=HEADERS)
    assert response.status_code==409 and response.json['code']=='DUPLICATE_USER_DATA'
    assert DATA['password'] not in response.text
    assert web.raw_post('/auth/register', DATA).status_code==400  # No CSRF, also with a valid session cookie.
    fallback=web.post('/auth/register', DATA)
    assert fallback.status_code==409 and DATA['password'] not in fallback.text
    assert re.search(r'name="password"[^>]*value="[^\"]+"',fallback.text) is None


def test_admin_slot_sort_stable_default_reverse_and_preserved_parameters(web, sessions, seeded):
    with sessions.begin() as session:
        for minutes in (90,100):
            session.add(BookingSlot(service_id=seeded['service'], starts_at=seeded['start'].replace(tzinfo=None),
                                    ends_at=(seeded['start']+timedelta(minutes=minutes)).replace(tzinfo=None),capacity=1))
    with sessions() as session:
        expected=session.scalars(select(BookingSlot.id).order_by(BookingSlot.starts_at,BookingSlot.id)).all()
    web.login(admin=True)
    for suffix, values in (('',expected),('?sort=asc',expected),('?sort=desc',list(reversed(expected)))):
        response=web.get('/admin/slots'+suffix)
        assert response.status_code==200
        assert [int(x) for x in re.findall(r'data-slot-id="(\d+)"',response.text)]==values
    response=web.get('/admin/slots?sort=desc&service=12&status=active')
    assert 'name="service" value="12"' in response.text and 'name="status" value="active"' in response.text
    assert '<option value="desc" selected>' in response.text
    assert web.get('/admin/slots?sort=starts_at;DROP').status_code==400
    web.logout(); web.login()
    assert web.get('/admin/slots?sort=desc').status_code==403


def test_catalog_combined_filters_and_single_semantic_card_link(web, seeded):
    response=web.get('/services?q=测试&category=99999999')
    assert response.status_code==200 and 'service-card-art' not in response.text
    response=web.get('/services?q=测试')
    assert '服务分类' in response.text and '<a class="service-card"' in response.text
    assert '<h3><a' not in response.text
    assert 'aria-labelledby="service-title-' in response.text
