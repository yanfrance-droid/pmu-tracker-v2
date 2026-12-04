import numpy as np

from pmutracker import model


def test_sans_modele_probas_du_marche():
    feats = {1: {}, 2: {}, 3: {}}
    out = model.predict(None, "TROT", feats, {1: 2.0, 2: 4.0, 3: 4.0})
    p = {n: v["p_marche"] for n, v in out.items()}
    assert abs(sum(p.values()) - 1) < 1e-9
    assert p[1] > p[2] == p[3]
    assert all(v["p_modele"] is None for v in out.values())


def test_softmax_somme_1():
    p = model._softmax(np.array([1.0, 2.0, 3.0]))
    assert abs(p.sum() - 1) < 1e-12 and p.argmax() == 2
