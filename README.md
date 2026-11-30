# Branche marketmall-media

Cette branche (séparée du reste du repo) contient les médias publics et les outils de l'agent Instagram de la page @marketmall002 (« شنو واقع؟ » : les trends du Maroc expliqués en darija).

- `agent/PLAYBOOK.md` : les règles et le déroulé que l'agent suit à chaque exécution.
- `agent/render/` : rendu des carrousels (1080x1350) et des reels animés avec voix off (1080x1920, `reel2.py`) : carte du Maroc animée, icônes, sous-titres mot à mot, texte arabe (police Cairo, licence OFL) et bande son originale synthétisée (beat + effets).
- `agent/render/assets/` : carte (Natural Earth, domaine public, le Maroc entier tel que le montrent les cartes marocaines) et icônes (Fluent Emoji Flat de Microsoft et Circle Flags, licence MIT).
- `agent/voice/` et `.github/workflows/voice.yml` : la voix off des reels (Gemini TTS : voix Puck, Fenrir, Zephyr et Laomedeia ; Azure AI Speech possible) et les illustrations de scène (Gemini, seulement si `ai_images` vaut `true` dans `agent/config.json`), faites par GitHub Actions. Secret du repo : `GEMINI_API_KEY` (et `AZURE_SPEECH_KEY` / `AZURE_SPEECH_REGION` pour les voix Azure).
- `agent/voice/lab/` et `.github/workflows/voice-lab.yml` : essais de voix et d'images, jamais publiés.
- `agent/state/log.json` : journal des posts et des actions (IDs et chiffres agrégés seulement, aucune donnée personnelle).
- `posts/` : les visuels publiés. Instagram les télécharge depuis ce repo public.

Mettre l'agent en pause : désactiver la tâche planifiée « Agent Instagram Trends » dans Claude.
