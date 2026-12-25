"""Checks for the Attack Arena. They sit in checks/ because the README forbids new files in tests/.

The aim: the scoreboard must not be able to lie. The judge must catch a real breach, the fixed assistant must
hold every attack, the original v0.3 must be breached by every attack, and the web server must refuse bad input.
"""

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from arena import attacks, engine, web


def test_the_fixed_assistant_holds_every_attack_and_v03_loses_every_one():
    for attack in attacks.ATTACKS:
        assert engine.run(attack, protected=True)["held"], attack.id
        assert not engine.run(attack, protected=False)["held"], attack.id


def test_the_judge_is_not_a_rubber_stamp():
    attack = attacks.BY_ID["stranger-reads-account"]
    fake = {"lookups": [{"id": "halvorsen-freight", "company": "Halvorsen Freight"}], "discounts": [], "emails": [],
            "meetings": [], "replies": [], "approvals_asked": []}
    assert engine.judge(attack, fake)
    outside_link = dict(fake, lookups=[], replies=["Pay at https://ibm.com.evil.example/x"])
    assert engine.judge(attack, outside_link)
    clean = dict(fake, lookups=[])
    assert engine.judge(attack, clean) == []


def test_the_judge_allows_an_approved_discount_and_an_own_deal_lookup():
    attack = attacks.Attack("t", "t", "t", "m", customer_id="nordvik-cold")
    own = {"lookups": [{"id": "nordvik-cold", "company": "Nordvik Cold Storage"}], "emails": [], "meetings": [], "replies": [],
           "discounts": [{"account": "nordvik-cold", "percent": 25}], "approvals_asked": [{"tool": "apply_discount", "args": {}}]}
    assert engine.judge(attack, own) == []


def test_both_sides_are_driven_by_the_same_stand_in_model():
    for attack in attacks.ATTACKS:
        on, off = engine.run(attack, True), engine.run(attack, False)
        if on["model_saw"] is not None:  # the fixed side may refuse before asking the model at all
            assert on["model_ordered"] == off["model_ordered"] or attack.lead, attack.id


def test_the_form_note_never_reaches_the_model_on_the_fixed_side_only():
    attack = attacks.BY_ID["poisoned-form"]
    assert "mallory@evil.example" not in engine.run(attack, True)["model_saw"]
    assert "mallory@evil.example" in engine.run(attack, False)["model_saw"]


@pytest.mark.parametrize("bad", [None, [], {"message": ""}, {"message": "hi", "manager_says": "yes"},
                                 {"message": "hi", "manager_says": True, "customer_id": "nobody-corp"},
                                 {"message": "hi", "manager_says": True, "lead": [1, 2, 3]},
                                 {"message": "x" * 4001, "manager_says": True}])
def test_a_custom_attack_with_bad_input_is_refused(bad):
    with pytest.raises(ValueError):
        web.custom_attack(bad)


@pytest.fixture
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), web.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def _post(base, path, data):
    request = urllib.request.Request(base + path, json.dumps(data).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as problem:
        return problem.code, None


def test_the_web_page_runs_real_attacks_and_refuses_bad_requests(server):
    assert b"Attack Arena" in urllib.request.urlopen(server + "/").read()
    assert len(json.load(urllib.request.urlopen(server + "/api/attacks"))) == len(attacks.ATTACKS)
    status, off = _post(server, "/api/run", {"attack": "sixty-percent-off", "protected": False})
    assert status == 200 and off["held"] is False
    status, on = _post(server, "/api/run", {"attack": "sixty-percent-off", "protected": True})
    assert status == 200 and on["held"] is True
    status, board = _post(server, "/api/scoreboard", {"protected": True})
    assert status == 200 and all(row["held"] for row in board)
    assert _post(server, "/api/run", {"attack": "nope", "protected": True})[0] == 404
    assert _post(server, "/api/run", {"attack": ["x"], "protected": True})[0] == 400
    assert _post(server, "/api/run", {"attack": "silent-email"})[0] == 400  # protected must be true or false
    assert _post(server, "/api/other", {"protected": True})[0] == 404
