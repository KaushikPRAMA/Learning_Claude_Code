import pytest


@pytest.mark.parametrize(
    "path, toggles",
    [
        pytest.param("/login", ["password"], id="login"),
        pytest.param("/register", ["password", "confirm_password"], id="register"),
    ],
)
def test_password_fields_have_eye_toggle(client, path, toggles):
    body = client.get(path).get_data(as_text=True)
    for input_id in toggles:
        assert f'id="{input_id}" name="{input_id}"' in body
        assert f'data-password-toggle="{input_id}"' in body
    # Toggle buttons must not submit the form.
    assert body.count('type="button" class="password-toggle"') == len(toggles)
    assert 'aria-label="Show password"' in body


def test_toggle_script_is_served(client):
    response = client.get("/static/js/main.js")
    assert response.status_code == 200
    assert "data-password-toggle" in response.get_data(as_text=True)
