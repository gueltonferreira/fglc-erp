from uuid import uuid4

from app.core.audit_service import _serialize_values


def test_serialize_values_converts_uuid():
    uid = uuid4()
    result = _serialize_values({'id': uid, 'name': 'Test'})
    assert result['id'] == str(uid)
    assert result['name'] == 'Test'


def test_serialize_values_nested():
    uid = uuid4()
    result = _serialize_values({'meta': {'user_id': uid}})
    assert result['meta']['user_id'] == str(uid)
