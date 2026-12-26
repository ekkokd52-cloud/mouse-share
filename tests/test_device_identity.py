import uuid

import pytest
from PySide6.QtCore import QSettings

from mouseshare.core.device_identity import DeviceIdentity


def create_settings(monkeypatch, tmp_path):
    settings = QSettings(
        str(tmp_path / "settings.ini"),
        QSettings.IniFormat
    )

    monkeypatch.setattr(
        "mouseshare.core.device_identity.QSettings",
        lambda *args: settings
    )

    return settings


def test_get_device_id_creates_and_saves_id(monkeypatch, tmp_path):
    settings = create_settings(monkeypatch, tmp_path)

    device_identity = DeviceIdentity()
    device_id = device_identity.get_device_id()

    assert isinstance(device_id, str)
    assert str(uuid.UUID(device_id)) == device_id
    assert settings.value("device_id") == device_id


def test_get_device_id_returns_existing_id(monkeypatch, tmp_path):
    settings = create_settings(monkeypatch, tmp_path)

    existing_id = str(uuid.uuid4())
    settings.setValue("device_id", existing_id)

    device_identity = DeviceIdentity()
    device_id = device_identity.get_device_id()

    assert device_id == existing_id
    assert settings.value("device_id") == existing_id


@pytest.mark.parametrize("invalid_id", ["invalid-uuid", ""])
def test_get_device_id_replaces_invalid_or_empty_id(
    monkeypatch,
    tmp_path,
    invalid_id
):
    settings = create_settings(monkeypatch, tmp_path)
    settings.setValue("device_id", invalid_id)

    device_identity = DeviceIdentity()
    device_id = device_identity.get_device_id()

    assert isinstance(device_id, str)
    assert str(uuid.UUID(device_id)) == device_id
    assert device_id != invalid_id
    assert settings.value("device_id") == device_id


def test_get_device_id_is_stable_between_instances(monkeypatch, tmp_path):
    settings = create_settings(monkeypatch, tmp_path)

    first_identity = DeviceIdentity()
    first_id = first_identity.get_device_id()

    second_identity = DeviceIdentity()
    second_id = second_identity.get_device_id()

    assert first_id == second_id
    assert settings.value("device_id") == first_id