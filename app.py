import os
import json
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="SimuTrail API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Configure Gemini
api_key = os.getenv("GEMINI_API_KEY")
if api_key and api_key != "VOTRE_CLE_API_GEMINI_ICI":
    genai.configure(api_key=api_key)

class GenerateRequest(BaseModel):
    text: str
    model: str = "gemini-3.1-flash-lite"

@app.get("/", response_class=HTMLResponse)
async def read_index():
    try:
        with open("index.html", "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return "Le fichier 'index.html' est introuvable."

@app.post("/api/generate")
async def generate_workout(request: GenerateRequest):
    if not api_key or api_key == "VOTRE_CLE_API_GEMINI_ICI":
        raise HTTPException(status_code=500, detail="Clé API Gemini non configurée sur le serveur. Veuillez éditer le fichier .env")
    
    prompt = f"""Vous êtes un expert en planification sportive de niveau mondial pour montres de sport Garmin, Coros et Suunto.
Votre rôle est d'analyser la description d'une séance d'entraînement de course à pied, cyclisme ou natation rédigée en langage naturel, et de la traduire dans un format JSON structuré rigoureux et conforme à nos exigences.

Voici la séance à analyser : "{request.text}"

Vous devez obligatoirement retourner UNIQUEMENT un objet JSON valide sans aucune explication de préambule ou de post-scriptum (n'utilisez aucun bloc de code markdown, retournez uniquement le texte brut JSON).

La structure attendue pour l'objet JSON est :
{{
  "workoutName": "Nom descriptif court de la séance en français",
  "description": "Résumé ultra-détaillé en français",
  "sportType": "running" | "cycling" | "swimming",
  "steps": [
    // Tableau ordonné d'étapes qui peuvent être de type "step" ou de type "repeat"
  ]
}}

Structure d'un objet étape "step" :
{{
  "id": "step_1", // chaine unique
  "type": "step",
  "stepType": "warmup" | "cooldown" | "interval" | "recovery" | "rest",
  "description": "Nom français court et approprié (ex: Echauffement, Effort intense, Récupération active)",
  "endCondition": "time" | "distance" | "lap.button",
  "endConditionValue": nombre (secondes si endCondition est "time", mètres si endCondition est "distance", null si endCondition est "lap.button"),
  "targetType": "no.target" | "pace.zone" | "heart.rate.zone",
  "targetValueOne": nombre (FC minimale en bpm, ou allure lente en mètres par seconde (m/s) pour la course),
  "targetValueTwo": nombre (FC maximale en bpm, ou allure rapide en mètres par seconde (m/s) pour la course),
  "zoneNumber": nombre (FC Zone de 1 à 5 si l'utilisateur demande explicitement une zone, sinon null)
}}

Structure d'un objet répétition "repeat" (pour les boucles d'intervalles comme 3x ou 10x) :
{{
  "id": "repeat_2", // chaine unique
  "type": "repeat",
  "numberOfIterations": nombre de boucles (ex: 3 pour 3x),
  "steps": [
    // Tableau ordonné d'objets "step" OU d'autres objets "repeat" imbriqués
  ]
}}

Règles de conversion critiques :
1. Boucles imbriquées : Le format supporte les répétitions dans des répétitions (ex: 3 fois (10x30" / 30")). Vous POUVEZ imbriquer un objet "repeat" dans la propriété "steps" d'un autre objet "repeat" si nécessaire.
2. Durées :
   - Traduire 20' ou 20 min en 1200 secondes.
   - Traduire 30" en 30 secondes.
   - Gérer la touche lap : Si le texte mentionne "touche lap", "appui lap", "récupération descente libre", ou "lap", mettre endCondition = "lap.button" et endConditionValue = null.
3. Allures (Pace) :
   - Si une allure est mentionnée (ex: "4:30/km", "3'20\"", "Allure 2'40"), utiliser targetType = "pace.zone".
   - Toujours renvoyer targetValueOne (vitesse min / allure lente) ET targetValueTwo (vitesse max / allure rapide) en m/s.
   - Si une seule allure est donnée (ex: "3'20\""), créez une fourchette de +/- 5 secondes (soit 3'25\" à 3'15\").
   - Calcul : Convertir en secondes, puis Formule: Vitesse = 1000 / secondes.
     - Ex: 3'20" (200s). Fourchette : 3'25" (205s) à 3'15" (195s).
     - targetValueOne (plus lent) = 1000 / 205 = 4.87
     - targetValueTwo (plus rapide) = 1000 / 195 = 5.12
4. Cardio (FC) :
   - Si l'utilisateur donne des zones (ex: "Zone 2", "FC Z2"), targetType = "heart.rate.zone" et zoneNumber = 2.
   - Si l'utilisateur donne une plage (ex: "FC 140-150"), targetType = "heart.rate.zone", targetValueOne = 140 et targetValueTwo = 150.
"""
    
    try:
        model = genai.GenerativeModel(request.model)
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(
                response_mime_type="application/json",
            )
        )
        
        text_result = response.text.strip()
        if text_result.startswith("```json"):
            text_result = text_result[7:]
        if text_result.endswith("```"):
            text_result = text_result[:-3]
            
        parsed_data = json.loads(text_result.strip())
        return JSONResponse(content=parsed_data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
