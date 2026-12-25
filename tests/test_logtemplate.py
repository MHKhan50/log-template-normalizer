from logtemplate.metrics import grouping_accuracy, pairwise_f1, template_accuracy
from logtemplate.parsers import Drain, mask


def test_mask_variables():
    assert mask("Receiving block blk_-160899 src: /10.250.19.102:54106 dest: /10.250.19.102:50010") == \
        "Receiving block <*> src: /<*> dest: /<*>"
    assert mask("uid=0 euid=0 rhost=220-135-151-1.example.net") == "uid=<*> euid=<*> rhost=<*>.example.net"
    assert mask("workerEnv.init() ok /etc/httpd/conf/workers2.properties") == "workerEnv.init() ok <*>"


def test_drain_groups_and_generalises():
    msgs = ["login accepted for alice from 10.0.0.1", "login accepted for bob from 10.0.0.2", "disk full on sda1",
            "login accepted for carol from 10.0.0.3", "disk full on sdb2"]
    groups, templates = Drain().parse(msgs)
    assert groups[0] == groups[1] == groups[3] and groups[2] == groups[4] and groups[0] != groups[2]
    assert templates[0] == "login accepted for <*> from <*>"


def test_metrics():
    truth = ["a", "a", "b", "b", "c"]
    assert grouping_accuracy(["x", "x", "y", "y", "z"], truth) == 1.0
    assert grouping_accuracy(["x", "x", "x", "x", "z"], truth) == 0.2          # only the c group is exact
    assert pairwise_f1(["x", "x", "y", "y", "z"], truth) == 1.0
    assert template_accuracy(["a <*> <*> b"], ["a <*> b"]) == 1.0


def test_spell_groups_variable_length_messages():
    from logtemplate.parsers import Spell

    msgs = ["open through proxy p1 HTTPS", "open through proxy p2 SOCKS5 extra", "close 120 bytes sent",
            "close 98 bytes sent", "open through proxy p3 HTTPS"]
    groups, templates = Spell().parse(msgs)
    assert groups[0] == groups[1] == groups[4] and groups[2] == groups[3] and groups[0] != groups[2]
    assert templates[2] == "close <*> bytes sent"


def test_spell_lcs_and_merge():
    from logtemplate.parsers import Spell

    a, b = "a x b c".split(), "a b y c".split()
    common = Spell.lcs(a, b)
    assert common == ["a", "b", "c"]
    assert Spell.merge(a, b, common) == ["a", "<*>", "b", "<*>", "c"]


def test_leave_one_system_out_never_uses_the_held_out_system():
    from logtemplate.experiment import SWEEP, loso

    # System A peaks at 0.8 only; the others peak at 0.3. A's held-out threshold must come from the others.
    sweep = {s: {str(t): (1.0 if t == 0.3 else 0.5) for t in SWEEP} for s in ("B", "C", "D")}
    sweep["A"] = {str(t): (1.0 if t == 0.8 else 0.0) for t in SWEEP}
    out = loso(sweep)
    assert out["A"]["threshold"] == 0.3 and out["A"]["ga"] == 0.0
    assert out["B"]["threshold"] == 0.3


def test_bootstrap_difference():
    from logtemplate.experiment import boot_mean_diff

    d, lo, hi = boot_mean_diff({"a": 0.5, "b": 0.6, "c": 0.7}, {"a": 0.6, "b": 0.7, "c": 0.8})
    assert abs(d - 0.1) < 1e-9 and lo <= d <= hi
