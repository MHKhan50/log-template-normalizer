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
