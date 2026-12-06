import json
import stat

from dyson_mcp.auth_store import load_auth, save_auth, StoredDevice


def test_save_load_roundtrip(tmp_path, monkeypatch):
    path = tmp_path / "auth.json"
    monkeypatch.setenv("DYSON_AUTH_FILE", str(path))
    save_auth(
        "a@b.com",
        "GB",
        {"token": "x", "tokenType": "Bearer"},
        [
            StoredDevice(
                serial="S1",
                name="Living Room",
                product_type="527",
                device_type="527",
                mqtt_product_type="527K",
                credential="local-cred",
            )
        ],
        path=path,
    )
    mode = path.stat().st_mode & 0o777
    assert mode == stat.S_IRUSR | stat.S_IWUSR
    loaded = load_auth(path)
    assert loaded.email == "a@b.com"
    assert loaded.devices[0].name == "Living Room"
    assert loaded.devices[0].mqtt_product_type == "527K"
    assert "local-cred" in path.read_text()
    payload = json.loads(path.read_text())
    assert payload["devices"][0]["credential"] == "local-cred"