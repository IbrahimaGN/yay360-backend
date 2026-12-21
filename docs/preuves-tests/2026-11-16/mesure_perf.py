"""Mesure du temps de lecture d'un dossier de grossesse (ENF-03) contre la plateforme locale.
Usage : python -I mesure_perf.py <chemin .env> <url de base> [nombre de mesures]
Le mot de passe de démonstration est lu dans .env et n'est jamais affiché."""
import json, pathlib, statistics, sys, time, urllib.request

fichier_env = pathlib.Path(sys.argv[1]).resolve(strict=True)
if fichier_env.name != '.env':
    sys.exit("Refus : le premier argument doit être un fichier .env.")
env = dict(l.split('=', 1) for l in fichier_env.read_text(encoding='utf-8').splitlines()
           if '=' in l and not l.lstrip().startswith('#'))
MDP = env['YAY360_DEMO_PASSWORD'].strip()
BASE = sys.argv[2].rstrip('/')
if not any(h in BASE for h in ('://localhost', '://127.0.0.1')):
    sys.exit("Refus : mesure réservée à la plateforme locale.")
N = int(sys.argv[3]) if len(sys.argv) > 3 else 100


def appel(methode, chemin, jeton=None, corps=None):
    req = urllib.request.Request(BASE + chemin, method=methode,
                                 data=json.dumps(corps).encode() if corps is not None else None)
    req.add_header('Content-Type', 'application/json')
    if jeton:
        req.add_header('Authorization', 'Bearer ' + jeton)
    debut = time.perf_counter()
    with urllib.request.urlopen(req, timeout=30) as r:
        brut = r.read()
    duree = (time.perf_counter() - debut) * 1000
    return r.status, (json.loads(brut) if brut else None), duree


_, c, _ = appel('POST', '/auth/login', corps={'email': 'mamadou.diallo.demo@yay360.sn', 'password': MDP})
jeton = c['token']
_, liste, _ = appel('GET', '/grossesses', jeton)
grossesses = liste if isinstance(liste, list) else liste.get('content', [])
gid = grossesses[0]['id']
print(f"Médecin connecté ; {len(grossesses)} grossesses suivies ; dossier mesuré : id {gid}")

for chemin, nom in ((f'/grossesses/{gid}', 'fiche grossesse'),
                    (f'/grossesses/{gid}/plan-cpn', 'plan des contacts'),
                    (f'/grossesses/{gid}/evaluation-risque', 'évaluation du risque')):
    for _ in range(10):                      # échauffement, non compté
        appel('GET', chemin, jeton)
    durees = []
    for _ in range(N):
        s, _, d = appel('GET', chemin, jeton)
        assert s == 200, s
        durees.append(d)
    durees.sort()
    p95 = durees[int(0.95 * N) - 1]
    print(f"{nom:22s} n={N}  médiane {statistics.median(durees):6.1f} ms  p95 {p95:6.1f} ms  "
          f"max {durees[-1]:6.1f} ms  > 300 ms : {sum(d > 300 for d in durees)}")
