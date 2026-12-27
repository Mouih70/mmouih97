# Playbook — chaîne YouTube « الحل ساهل »

Demandes de Mohammed du 27/12/2026 : la chaîne ne reprend pas « شنو واقع؟ ». Elle donne aux gens des idées nouvelles et des solutions aux problèmes qu'ils vivent tous les jours. Il a vu et validé la 1re vidéo (`yt-01-nassab`) : c'est le modèle à suivre. Publication automatique, une vidéo par jour. Ce fichier ne change que sur demande de Mohammed.

## Règles absolues
1. Une seule chaîne : `UCj5O9b1oxd2C0RGOkE-FEsQ`. Seule action de publication : Zapier YouTube `upload_video`. Jamais de suppression, de commentaire, d'abonnement chez d'autres, d'achat de vues, ni l'action « API Request ».
2. 1 Short par jour, 35 par mois au plus (Zapier gratuit : 100 tâches par mois, 2 par appel réussi à partir du 05/01/2027 ; limiter aussi les lectures Zapier).
3. Contenu original : texte, dessins et voix maison. Jamais la vidéo, l'image, la musique ou le script d'un autre.
4. Chaque fait (chiffre, règle, procédure, conseil d'une institution) vient de 2 sources fiables, relues le jour même. Un conseil de bon sens se dit comme un conseil, jamais comme un chiffre ou une étude. La solution doit vraiment marcher et être faisable sans danger.
5. Sujets interdits : santé, régimes, médicaments, placements, crédit et crypto, droit personnalisé, politique, religion, sexe, mineurs, personnes privées, marques critiquées, réparation électrique, gaz ou tout geste dangereux.
6. Repo public : aucune clé, aucun nom, aucun commentaire recopié. `python3 agent/security/check_secrets.py` doit dire `ok` avant chaque push.
7. N'écrire que dans `youtube/` et `agent/voice/lab/yt-*/`. Ne jamais toucher `posts/`, `agent/state/`, `agent/config.json`, ni les scripts : l'agent Instagram utilise la même branche.
8. Metricool : lecture seule.

## Déroulé
1. Branche `marketmall-media`, `git pull --rebase`, lire `youtube/state.json`. Si un Short du jour y est déjà, s'arrêter. Si `state.json` contient un dossier `pending` (rendu, pas publié), le publier d'abord.
2. Choisir le problème : la file `ideas` de `state.json` d'abord. En rajouter chaque semaine : questions que les gens posent (WebSearch, « كيفاش… », « علاش… »), problèmes de saison. Garder celui que le plus de gens vivent chaque semaine et dont la solution tient en 3 étapes. Jamais 2 fois le même problème ; alterner les thèmes (téléphone, maison, budget de tous les jours, administration, organisation, voiture).
3. Écrire 3 accroches, garder la meilleure : le problème en une phrase, 9 mots au plus, réponse dans la vidéo.
4. `agent/voice/lab/yt-NN-<slug>/spec.json`, sur le modèle de `yt-01-nassab` : 7 scènes, 85 à 120 mots, 30 à 45 s. Problème ; pourquoi ça arrive ; 3 étapes ou signes ; le geste à faire aujourd'hui ; la question aux gens. `tag` « مشكل وحل ». Tourner `look`, `accent` et `voice` (puck, fenrir, zephyr, laomedeia). Pas de champ `search` (mal cadré) : utiliser `stat`.
5. `python3 agent/render/voice.py send <dossier>`, puis `wait <dossier> 540`. Quota ou erreur : pas de vidéo ce jour-là, noter dans `errors`, prévenir Mohammed.
6. `python3 agent/youtube/make_short.py <dossier>` (3 minutes, timeout large), `check_media.py`, puis regarder une image par scène et la dernière : texte entier, rien de coupé, rien qui se chevauche, sous-titres identiques au texte. Corriger et refaire si besoin.
7. `youtube/<dossier>/meta.json` : `title` (70 caractères au plus, en arabe, le problème avec les mots que les gens cherchent, vrai), `description` (le problème, la question, les étapes, les sources, « الصوت ف هاد الفيديو مولد بالذكاء الاصطناعي », 3 hashtags dont #Shorts), `tags` (8 à 12, arabe et français).
8. `check_secrets.py`, commit, `git pull --rebase`, push.
9. Publier avec `upload_video` : URL de `python3 agent/render/urls.py` (raw en 2e essai), `public`, `made_for_kids` false, langues `ar`, `category_id` 26. Réponse ambiguë : chercher la vidéo avec `find_video` avant tout nouvel essai, jamais deux fois la même.
10. Ajouter le Short à `state.json` (`date`, `folder`, `title`, `theme`, `video_id`, `url`, `duration_s`, `stats`), commit, push, PushNotification avec titre et lien.

## Apprendre
- Metricool (marque 8294228) : `YTVP05` lien, `YTVP06` vues, `YTVP08` durée moyenne regardée, `YTVP09` j'aime, `YTVP11` commentaires, `YTVP12` partages. Mettre à jour les 14 derniers jours. Donnée absente : `null`, jamais inventée.
- Dimanche : abonnés (`YTEV01`), gagnés (`YTEV05`), vues, meilleur Short et pourquoi, une chose à changer ; dans `weekly` et envoyé à Mohammed.
- À partir de 10 Shorts : 60 % sur les thèmes qui marchent, 40 % de tests. Un constat par ligne dans `learnings`.
- Repo à 800 Mo ou plus : prévenir Mohammed.
