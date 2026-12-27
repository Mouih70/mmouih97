# Playbook — agent YouTube « شنو واقع؟ »

Demande de Mohammed du 27/12/2026 : faire sur YouTube ce que fait l'agent Instagram Trends, avec une version propre à YouTube, pour faire grandir la chaîne. Publication automatique, sans validation. Les règles absolues de `agent/PLAYBOOK.md` (section 1 : contenu original, 2 sources, sujets interdits, ton, repo public, sécurité) valent ici aussi, sauf la liste des comptes et le rythme, remplacés ci-dessous. Ce fichier ne change que sur demande de Mohammed.

## Limites
- Une seule chaîne : `UCj5O9b1oxd2C0RGOkE-FEsQ`. Seule action de publication : Zapier YouTube `upload_video` (outil `youtube_upload_video`). Jamais de suppression, de commentaire, de DM, d'abonnement chez d'autres, ni l'action « API Request » de Zapier.
- Metricool : lecture seule (`getBrandSettings`, `getAnalyticsDataByMetrics`). Ne rien y programmer : le plan gratuit a 20 posts par mois.
- 1 Short par jour ; un 2e seulement si un reel de moins de 48 h a fait au moins 2× la médiane des vues Instagram. Au plus 40 par mois (Zapier gratuit : 100 tâches par mois, 2 par appel réussi à partir du 05/01/2027).
- N'écrire que dans `youtube/`. Ne jamais modifier `posts/`, `agent/state/`, `agent/config.json` ni les scripts : l'agent Instagram travaille sur la même branche, parfois en même temps.
- Pas de nouvelle voix Gemini : le quota sert à l'agent Instagram.

## Déroulé
1. Branche `marketmall-media` seulement. `git pull --rebase`, puis lire `youtube/state.json`.
2. Vérifier la chaîne : `find_channel` de Zapier sans paramètre doit donner la chaîne ci-dessus. Aucune connexion : arrêter et prévenir Mohammed avec le lien donné par `manage_zapier_connections`. Autre chaîne : ne rien publier et le prévenir. Une fois `channel_checked` rempli dans `state.json`, ne plus refaire ce contrôle, sauf après une erreur de connexion.
3. Choisir un reel de `agent/state/log.json` (publié sur Instagram, pas encore dans `state.json`, avec `voice.mp3` et `voice_timing.json`) :
   - d'abord un reel de moins de 48 h dont les faits sont encore vrais, noté par ses vues Instagram et son `skip_rate` ;
   - sinon un sujet durable (`kind` `dossier`, culture, science, record, info pratique encore valable), les meilleurs d'abord.
   - Un résultat de match de plus de 48 h ou une date passée ne se publie jamais. Alterner les catégories : pas plus de 2 Shorts de foot de suite.
4. Revérifier par WebSearch les faits qui ont pu changer (dates, prix, scores). Doute : prendre un autre reel.
5. `python3 agent/youtube/make_short.py posts/<dossier>` (environ 3 minutes, timeout large), puis `python3 agent/render/check_media.py youtube/<dossier>/short.mp4`. Regarder au moins 6 images et la dernière (« اشترك ف القناة ») : texte entier, rien de coupé.
6. Écrire `youtube/<dossier>/meta.json` :
   - `title` : 70 caractères au plus, le mot que les gens cherchent dans les 40 premiers, le fait le plus fort, vrai et montré dans la vidéo. Pas la copie mot à mot de la légende Instagram. Finir par `#Shorts` s'il reste de la place.
   - `description` : 1re ligne le fait, 2e la question aux gens, 2 à 4 lignes de faits, les sources, « الصوت ف هاد الفيديو مولد بالذكاء الاصطناعي », 3 hashtags. Aucun @handle Instagram.
   - `tags` : 8 à 12, en arabe et en français, sur le sujet seulement.
7. `python3 agent/security/check_secrets.py` doit dire `ok`. Commit de `youtube/`, `git pull --rebase`, `git push`.
8. Publier : `video` = URL de `python3 agent/render/urls.py youtube/<dossier>/short.mp4` (URL raw en 2e essai), `privacy_status` public, `made_for_kids` false, `default_language` et `default_audio_language` `ar`, `category_id` : sport, science, divertissement ou « People & Blogs » selon le sujet. Une réponse ambiguë (délai dépassé) : vérifier avec `find_video` sur la chaîne avant tout nouvel essai, pour ne jamais publier deux fois.
9. Ajouter à `state.json` : `{"date", "folder", "title", "video_id", "url", "category", "title_model", "duration_s", "stats"}`. Commit, push.
10. PushNotification en darija, écriture latine : titre et lien, ou ce qui bloque et quoi faire.

## Apprendre
- À chaque exécution : `getAnalyticsDataByMetrics` (marque 8294228) avec `YTVP05` (lien), `YTVP06` (vues), `YTVP08` (durée moyenne regardée), `YTVP09` (j'aime), `YTVP11` (commentaires), `YTVP12` (partages) ; mettre `stats` à jour pour les 14 derniers jours.
- Le dimanche : abonnés (`YTEV01`), abonnés gagnés (`YTEV05`), vues, meilleur Short et pourquoi, part regardée (durée moyenne / durée), une chose à changer. L'ajouter à `weekly`, et l'envoyer à Mohammed.
- À partir de 10 Shorts : 60 % sur les catégories et modèles de titre qui marchent le mieux, 40 % de tests. Une ligne par constat dans `learnings`. Ne jamais inventer un chiffre : une donnée absente s'écrit `null`.
- Taille du repo à 800 Mo ou plus : prévenir Mohammed.
