import pytest

from mouseshare.network.protocol import BaseMessage, MessageType


def test_message_round_trip():
    original_message = BaseMessage(
        message_type=MessageType.PING,
        source_id="device_1",
        destination_id="device_2",
        payload={},
    )

    serialized_data = original_message.to_bytes()
    restored_message = BaseMessage.from_bytes(serialized_data)

    assert restored_message.message_type == original_message.message_type
    assert restored_message.source_id == original_message.source_id
    assert restored_message.destination_id == original_message.destination_id
    assert restored_message.payload == original_message.payload


def test_from_bytes_rejects_non_bytes():
    with pytest.raises(TypeError):
        BaseMessage.from_bytes("this is not bytes")


def test_from_bytes_rejects_invalid_json():
    with pytest.raises(ValueError, match="Invalid JSON data."):
        BaseMessage.from_bytes(b"invalid json")


def test_from_bytes_rejects_invalid_utf8():
    with pytest.raises(ValueError, match="Invalid UTF-8 data."):
        BaseMessage.from_bytes(b"\xff\xfe\xfa")


def test_from_dict_rejects_non_dict():
    with pytest.raises(TypeError, match="Data must be a dictionary."):
        BaseMessage.from_dict("not a dictionary")


def test_from_dict_rejects_missing_fields():
    data = {
        "message_type": "ping",
        "source_id": "device_1",
        "destination_id": "device_2",
    }

    with pytest.raises(
        ValueError,
        match="Invalid message fields.",
    ):
        BaseMessage.from_dict(data)


def test_from_dict_rejects_extra_fields():
    data = {
        "message_type": "ping",
        "source_id": "device_1",
        "destination_id": "device_2",
        "payload": {},
        "extra": "not allowed",
    }

    with pytest.raises(
        ValueError,
        match="Invalid message fields.",
    ):
        BaseMessage.from_dict(data)


def test_from_dict_rejects_invalid_message_type():
    data = {
        "message_type": 123,
        "source_id": "device_1",
        "destination_id": "device_2",
        "payload": {},
    }

    with pytest.raises(TypeError, match="message_type must be a string."):
        BaseMessage.from_dict(data)


@pytest.mark.parametrize(
    "field, invalid_value, expected_error",
    [
        ("source_id", 123, "source_id must be a string."),
        ("destination_id", 123, "destination_id must be a string."),
        ("payload", "invalid", "payload must be a dictionary."),
    ],
)
def test_from_dict_rejects_invalid_field_types(
    field,
    invalid_value,
    expected_error,
):
    data = {
        "message_type": "ping",
        "source_id": "device_1",
        "destination_id": "device_2",
        "payload": {},
    }

    data[field] = invalid_value

    with pytest.raises(TypeError, match=expected_error):
        BaseMessage.from_dict(data)


def test_from_dict_rejects_unknown_message_type():
    data = {
        "message_type": "unknown",
        "source_id": "device_1",
        "destination_id": "device_2",
        "payload": {},
    }

    with pytest.raises(ValueError):
        BaseMessage.from_dict(data)


def test_base_message_rejects_invalid_payload():
    with pytest.raises(
        TypeError,
        match="payload must be a dictionary.",
    ):
        BaseMessage(
            message_type=MessageType.PING,
            source_id="device_1",
            destination_id="device_2",
            payload="invalid",
        )


def test_base_message_rejects_invalid_message_type():
    with pytest.raises(TypeError):
        BaseMessage(
            message_type="ping",
            source_id="device_1",
            destination_id="device_2",
            payload={},
        )


@pytest.mark.parametrize(
    "field, invalid_value",
    [
        ("source_id", 123),
        ("destination_id", 123),
    ],
)
def test_base_message_rejects_invalid_id_types(field, invalid_value):
    data = {
        "message_type": MessageType.PING,
        "source_id": "device_1",
        "destination_id": "device_2",
        "payload": {},
    }

    data[field] = invalid_value

    with pytest.raises(TypeError):
        BaseMessage(**data)


def test_hello_message_round_trip():
    original_message = BaseMessage(
        message_type=MessageType.HELLO,
        source_id="device_a",
        destination_id="device_b",
        payload={},
    )

    serialized_data = original_message.to_bytes()
    restored_message = BaseMessage.from_bytes(serialized_data)

    assert restored_message.message_type == MessageType.HELLO
    assert restored_message.source_id == "device_a"
    assert restored_message.destination_id == "device_b"
    assert restored_message.payload == {}