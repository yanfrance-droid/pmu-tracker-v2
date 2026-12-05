"""Ajouter la vitesse (réduction kilométrique, trot) au calcul des chances : fait-il mieux sur des courses jamais vues ?
Même méthode que l'entraînement de l'appli (model.train_and_validate) : logit conditionnel, apprentissage sur les
courses anciennes, test sur les récentes. On compare, sur les MÊMES courses de test, le calcul actuel et le calcul
avec vitesse. Deux découpages : test = 30 % les plus récentes (celui de l'appli) ; test = 40–70 % (appris sur les
40 % les plus anciennes). Lecture seule : rien n'est enregistré, le modèle de l'appli n'est pas touché.
Résultat (déc. 2026) : rien de sûr pour le calcul des chances ; amélioration sûre de la note historique au trot,
d'où FEATURES_HISTORIQUE = FEATURES_SANS_MARCHE + VARIABLES_VITESSE (2.0.25).
Usage : PYTHONPATH=. python outils/etude_vitesse_modele.py"""
import numpy as np

from pmutracker import db, features, model

VITESSE = features.VARIABLES_VITESSE      # calculées par FeatureBuilder._vitesse (trot)


def mesure(tr, te, cols):
    mu, sd = model._standardise(tr, cols)
    b = model.fit(tr, cols, mu, sd)
    ll = model.loglik_par_course(te, cols, mu, sd, b)
    probs = [model._softmax(((s.X[:, cols] - mu) / sd) @ b) for s in te]
    return ll, probs, b


def ic(d, rng=np.random.default_rng(0)):
    boots = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)]
    return np.percentile(boots, [2.5, 97.5])


def main():
    tous = features.COLONNES                   # FEATURES puis les variables de vitesse
    with db.session() as con:
        samples = model.build_samples(con)
    samples.sort(key=lambda s: (s.jour, s.course_id))
    base = list(range(len(features.FEATURES)))
    avec = list(range(len(tous)))
    sm = [tous.index(f) for f in features.FEATURES_SANS_MARCHE]
    sm_v = sm + [tous.index(f) for f in VITESSE]
    pc = lambda x: f"{100 * x:.1f} %"
    for g in model.GROUPES:
        S = [s for s in samples if s.groupe == g]
        print(f"\n=== {g} : {len(S)} courses")
        for nom, a, b in (("test = 30 % les plus récentes (découpage de l'appli)", None, 0.7), ("test = 40–70 %", 0.4, 0.7)):
            if a is None:
                tr, te = S[:int(len(S) * b)], S[int(len(S) * b):]
            else:
                tr, te = S[:int(len(S) * a)], S[int(len(S) * a):int(len(S) * b)]
            llk = model.ll_marche(te)
            ll0, p0, _ = mesure(tr, te, base)
            ll1, p1, coef = mesure(tr, te, avec)
            d0, d1, d10 = ll0 - llk, ll1 - llk, ll1 - ll0
            i0, i1, i10 = ic(d0), ic(d1), ic(d10)
            top3 = lambda probs: np.mean([te[k].nums[int(np.argmax(p))] in te[k].top3 for k, p in enumerate(probs)])
            gagn = lambda probs: np.mean([int(np.argmax(p)) == te[k].gagnant for k, p in enumerate(probs)])
            fav_g = np.mean([int(np.argmin(s.cotes)) == s.gagnant for s in te])
            fav_t = np.mean([s.nums[int(np.argmin(s.cotes))] in s.top3 for s in te])
            print(f"  {nom} — {len(te)} courses de test")
            print(f"     gain sur les cotes (log-vraisemblance/course) : actuel {d0.mean():+.4f} IC [{i0[0]:+.4f} ; {i0[1]:+.4f}]"
                  f" · avec vitesse {d1.mean():+.4f} IC [{i1[0]:+.4f} ; {i1[1]:+.4f}]")
            print(f"     apport de la vitesse : {d10.mean():+.4f} IC [{i10[0]:+.4f} ; {i10[1]:+.4f}]  → "
                  + ("SÛR" if i10[0] > 0 else "pas prouvé"))
            print(f"     n°1 gagnant : favori {pc(fav_g)} · actuel {pc(gagn(p0))} · avec vitesse {pc(gagn(p1))}"
                  f"   |   n°1 dans les 3 premiers : favori {pc(fav_t)} · actuel {pc(top3(p0))} · avec vitesse {pc(top3(p1))}")
            if g == "TROT":
                print("     poids de la vitesse : " + " · ".join(f"{f} {coef[tous.index(f)]:+.3f}" for f in VITESSE))
            # note historique (sans la cote) : la vitesse l'améliore-t-elle ?
            h0, q0, _ = mesure(tr, te, sm)
            h1, q1, _ = mesure(tr, te, sm_v)
            ih = ic(h1 - h0)
            print(f"     note historique (sans cote) : apport de la vitesse {np.mean(h1 - h0):+.4f} IC [{ih[0]:+.4f} ; {ih[1]:+.4f}]"
                  f" · n°1 gagnant {pc(gagn(q0))} → {pc(gagn(q1))} · n°1 dans les 3 premiers {pc(top3(q0))} → {pc(top3(q1))}")


if __name__ == "__main__":
    main()
