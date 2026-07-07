import json
from uuid import UUID, uuid4

from app.modules.workflow.domain.json_payload import json_safe


def test_json_safe_serializes_uuid_context():
    lead_id = uuid4()
    owner_id = uuid4()
    context = {
        'lead_id': lead_id,
        'client_id': None,
        'lot_id': uuid4(),
        'development_id': uuid4(),
        'owner_id': owner_id,
    }
    safe = json_safe(context)
    json.dumps(safe)
    assert safe['lead_id'] == str(lead_id)
    assert safe['owner_id'] == str(owner_id)


def test_json_safe_serializes_nested_metadata():
    metadata = {
        'document_ids': [uuid4(), uuid4()],
        'notes': 'ok',
    }
    safe = json_safe(metadata)
    json.dumps(safe)
    assert all(isinstance(item, str) for item in safe['document_ids'])
