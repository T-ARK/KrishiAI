"""AI Plant Doctor combining OpenCV/Pillow/Scikit-learn CV diagnostics with optional Vision LLM."""

import io
import json
from pathlib import Path
import re
import uuid
from typing import Any, Optional

import cv2
from fastapi import HTTPException, UploadFile
import numpy as np
from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.schemas.schemas import strip_unsafe_markup
from app.services.i18n_service import get_language_display_name
from app.services.rag_service import retrieve_relevant_knowledge
from ml.train_disease_classifier import load_or_train_model

ALLOWED_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

EXPERT_WARNINGS = {
    "en": (
        "Important Advisory Notice: A photograph alone cannot definitively confirm a plant disease, nutrient disorder, or pest outbreak. "
        "Do not apply synthetic pesticides or fungicides solely from image screening — consult a qualified Krishi Vigyan Kendra (KVK) "
        "specialist or local Agricultural Officer for field verification."
    ),
    "hi": (
        "महत्वपूर्ण सलाह: केवल एक फोटो के आधार पर पौधे के रोग, पोषक कमी या कीट प्रकोप की पक्की पुष्टि नहीं की जा सकती। "
        "केवल तस्वीर जांच के आधार पर रासायनिक कीटनाशक या फफूंदनाशी न डालें — खेत सत्यापन के लिए नजदीकी कृषि विज्ञान केंद्र (KVK) या कृषि अधिकारी से परामर्श लें।"
    ),
    "ml": (
        "പ്രധാന നിർദ്ദേശം: ഒരു ഫോട്ടോ മാത്രം നോക്കി സസ്യരോഗമോ പോഷകക്കുറവോ കീടബാധയോ പൂർണ്ണമായി സ്ഥിരീകരിക്കാനാവില്ല. "
        "ചിത്രപരിശോധന മാത്രം അടിസ്ഥാനമാക്കി രാസകീടനാശിനികളോ കുമിൾനാശിനികളോ പ്രയോഗിക്കരുത് — കൃഷിഭവൻ / KVK വിദഗ്ധരുമായി നേരിട്ട് പരിശോധിക്കുക."
    ),
}

CONDITION_GUIDANCE: dict[str, dict[str, dict[str, Any]]] = {
    "healthy_foliage": {
        "en": {
            "label": "Predominantly Healthy Foliage (Low Visible Stress Indicators)",
            "causes": ["Leaf surface shows strong green chlorophyll coverage with minimal visible necrosis or fungal coating."],
            "steps": [
                "Continue routine weekly scouting on both upper and lower leaf surfaces.",
                "If early symptoms exist on other plants not captured here, upload close-ups of the affected area.",
            ],
            "prevention": [
                "Maintain balanced irrigation and Soil Health Card-guided nutrition.",
                "Keep field bunds weed-free to reduce pest reservoirs.",
            ],
        },
        "hi": {
            "label": "मुख्यतः स्वस्थ पत्तियाँ (कम दृश्य तनाव संकेत)",
            "causes": ["पत्ती की सतह पर अच्छा हरा क्लोरोफिल और न्यूनतम धब्बे या फफूंद संकेत दिखाई दे रहे हैं।"],
            "steps": [
                "पत्तियों की ऊपरी और निचली सतह का साप्ताहिक निरीक्षण जारी रखें।",
                "यदि किसी अन्य पौधे पर शुरुआती लक्षण दिखें तो प्रभावित हिस्से की साफ फोटो अपलोड करें।",
            ],
            "prevention": [
                "संतुलित सिंचाई और सॉइल हेल्थ कार्ड आधारित पोषण बनाए रखें।",
                "कीट आश्रय कम करने के लिए मेड़ों को खरपतवार-मुक्त रखें।",
            ],
        },
        "ml": {
            "label": "പൊതുവെ ആരോഗ്യമുള്ള ഇലകൾ (കുറഞ്ഞ രോഗലക്ഷണങ്ങൾ മാത്രം)",
            "causes": ["ഇലയുടെ ഉപരിതലത്തിൽ നല്ല പച്ച നിറവും കുറഞ്ഞ കരിച്ചിലോ പൂപ്പൽ ലക്ഷണങ്ങളോ മാത്രമാണുള്ളത്."],
            "steps": [
                "ഇലകളുടെ മുകൾഭാഗവും അടിഭാഗവും ആഴ്ചതോറും പതിവായി പരിശോധിക്കുന്നത് തുടരുക.",
                "മറ്റ് ചെടികളിൽ പ്രാരംഭ ലക്ഷണങ്ങൾ കണ്ടാൽ ആ ഭാഗത്തിന്റെ അടുത്ത ഫോട്ടോ അപ്‌ലോഡ് ചെയ്യുക.",
            ],
            "prevention": [
                "സമീകൃത ജലസേചനവും സോയിൽ ഹെൽത്ത് കാർഡ് പ്രകാരമുള്ള വളപ്രയോഗവും പാലിക്കുക.",
                "കീടങ്ങളുടെ സാന്നിധ്യം കുറയ്ക്കാൻ വരമ്പുകൾ കളകളിൽ നിന്ന് വൃത്തിയായി സൂക്ഷിക്കുക.",
            ],
        },
    },
    "chlorosis_nutrient_or_viral_stress": {
        "en": {
            "label": "Possible Chlorosis (Nutrient Imbalance, Root/Drainage Stress, or Viral/Sucking Pest Stress)",
            "causes": [
                "Nitrogen, Magnesium, or micronutrient (Iron/Zinc) deficiency",
                "Root-zone waterlogging, root rot, or root-knot nematode damage impairing nutrient uptake",
                "Sucking insects (whiteflies, thrips, mites) or viral mosaic chlorosis",
            ],
            "steps": [
                "Inspect whether yellowing begins on older lower leaves (often N/Mg/root stress) or younger upper leaves (often Fe/Zn/viral).",
                "Check soil drainage and gently inspect roots and stem collar for rot or galls.",
                "Avoid blind urea or pesticide sprays; consult your local KVK officer if yellowing spreads.",
            ],
            "prevention": [
                "Improve drainage channels before heavy rains and mulch lightly.",
                "Conduct a laboratory Soil Health Card test before modifying fertilizer schedules.",
            ],
        },
        "hi": {
            "label": "संभावित क्लोरोसिस / पीलापन (पोषक कमी, जलभराव या रस चूसक कीट/विषाणु तनाव)",
            "causes": [
                "नाइट्रोजन, मैग्नीशियम या सूक्ष्म पोषक तत्वों (आयरन/जिंक) की कमी",
                "जड़ क्षेत्र में जलभराव, जड़ सड़न या नेमाटोड क्षति जिससे पोषण रुकता है",
                "रस चूसने वाले कीट (सफेद मक्खी, थ्रिप्स, माइट्स) या विषाणु मोज़ेक तनाव",
            ],
            "steps": [
                "देखें कि पीलापन निचली पुरानी पत्तियों से शुरू हुआ या नई ऊपरी पत्तियों से।",
                "खेत की जल निकासी व तने के आधार/जड़ों में सड़न या गांठों की जांच करें।",
                "बिना जांच यूरिया या कीटनाशक न डालें; फैलने पर KVK विशेषज्ञ से संपर्क करें।",
            ],
            "prevention": [
                "भारी बारिश से पहले जल निकासी सुधारें और हल्की मल्चिंग करें।",
                "खाद बदलने से पहले प्रयोगशाला मिट्टी परीक्षण (Soil Health Card) कराएं।",
            ],
        },
        "ml": {
            "label": "സാധ്യമായ ക്ലോറോസിസ് / ഇല മഞ്ഞളിപ്പ് (പോഷകക്കുറവ്, നീർവാർച്ചാ പ്രശ്നം അല്ലെങ്കിൽ നീരൂറ്റിക്കുടിക്കുന്ന കീടങ്ങൾ)",
            "causes": [
                "നൈട്രജൻ, മഗ്നീഷ്യം അല്ലെങ്കിൽ ഇരുമ്പ്/സിങ്ക് പോലുള്ള സൂക്ഷ്മപോഷകങ്ങളുടെ കുറവ്",
                "വേരിൽ വെള്ളം കെട്ടിനിൽക്കൽ, വേരുചീയൽ അല്ലെങ്കിൽ നിമവിര ബാധ",
                "നീരൂറ്റിക്കുടിക്കുന്ന കീടങ്ങൾ (വെള്ളീച്ച, തൃപ്സ്, മൈറ്റുകൾ) അല്ലെങ്കിൽ വൈറസ് രോഗം",
            ],
            "steps": [
                "മഞ്ഞളിപ്പ് താഴെയുള്ള പഴയ ഇലകളിലാണോ മുകളിലെ ഇളം ഇലകളിലാണോ തുടങ്ങിയതെന്ന് പരിശോധിക്കുക.",
                "മണ്ണിലെ നീർവാർച്ചയും തണ്ടിന്റെ ചുവടും വേരുകളിൽ മുഴകളോ ചീയലോ ഉണ്ടോ എന്നും പരിശോധിക്കുക.",
                "ഉറപ്പിക്കാതെ അമിത യൂറിയയോ രാസവസ്തുക്കളോ ഉപയോഗിക്കരുത്; KVK വിദഗ്ധരെ സമീപിക്കുക.",
            ],
            "prevention": [
                "കനത്ത മഴയ്ക്ക് മുമ്പ് നീർവാർച്ചാ ചാലുകൾ തുറന്ന് പുതയിടുക.",
                "വളപ്രയോഗത്തിൽ മാറ്റം വരുത്തുന്നതിന് മുമ്പ് ലാബ് മണ്ണ് പരിശോധന നടത്തുക.",
            ],
        },
    },
    "necrotic_leaf_spot_or_blight": {
        "en": {
            "label": "Possible Leaf Spot or Blight Pattern (Fungal / Bacterial Lesion Indicators)",
            "causes": [
                "Fungal leaf spot or blight (e.g., Alternaria, Cercospora, Blast, Sigatoka depending on crop)",
                "Bacterial leaf spot accelerated by rain-splash or high humidity",
                "Localized sunscald or mechanical/chemical leaf burn",
            ],
            "steps": [
                "Inspect lesion margins (concentric rings, yellow halos, or water-soaked edges) and check leaf undersides.",
                "Avoid overhead irrigation during evening hours so leaves dry rapidly.",
                "Remove severely spotted lower leaves away from the crop bed; verify with KVK before applying any fungicide/bactericide.",
            ],
            "prevention": [
                "Use organic mulch to stop soil splash onto lower leaves and maintain wide spacing for airflow.",
                "Rotate crops and use disease-free seed or tissue-culture planting material.",
            ],
        },
        "hi": {
            "label": "संभावित पर्ण धब्बा या झुलसा लक्षण (फफूंद / जीवाणु घाव संकेत)",
            "causes": [
                "फफूंद जनित पर्ण धब्बा या झुलसा (जैसे अल्टरनेरिया, ब्लास्ट या सिगाटोका)",
                "बारिश की छींटों और उच्च नमी से फैलने वाला जीवाणु पर्ण धब्बा",
                "तेज धूप झुलसन या रासायनिक/यांत्रिक पत्ती जलन",
            ],
            "steps": [
                "धब्बों के किनारों (गोल छल्ले, पीला घेरा या पानी से भीगे किनारे) और निचली सतह की जांच करें।",
                "शाम के समय ऊपर से सिंचाई बंद रखें ताकि पत्तियां सूखी रहें।",
                "अत्यधिक धब्बेदार निचली पत्तियां हटाकर दूर नष्ट करें और छिड़काव से पहले KVK से पुष्टि कराएं।",
            ],
            "prevention": [
                "मिट्टी की छींटें रोकने के लिए मल्चिंग करें और हवा के लिए उचित दूरी रखें।",
                "रोग-मुक्त बीज व फसल चक्र का पालन करें।",
            ],
        },
        "ml": {
            "label": "സാധ്യമായ ഇലപ്പുള്ളി അല്ലെങ്കിൽ ബ്ലൈറ്റ് (ഫംഗസ് / ബാക്ടീരിയ പാടുകൾ)",
            "causes": [
                "ഫംഗസ് ഇലപ്പുള്ളി അല്ലെങ്കിൽ ബ്ലൈറ്റ് (വിളയനുസരിച്ച് ആൾട്ടർനേറിയ, ബ്ലാസ്റ്റ്, സിഗറ്റോക്ക മുതലായവ)",
                "മഴത്തുള്ളികൾ വഴി പടരുന്ന ബാക്ടീരിയൽ ഇലപ്പുള്ളി",
                "സൂര്യതാപം അല്ലെങ്കിൽ രാസവസ്തുക്കൾ മൂലമുള്ള പൊള്ളൽ",
            ],
            "steps": [
                "പാടുകളുടെ അരികുകൾ (വളയങ്ങൾ, മഞ്ഞ വലയം, നനഞ്ഞ അരികുകൾ) കൂടാതെ ഇലയുടെ അടിഭാഗവും പരിശോധിക്കുക.",
                "വൈകുന്നേരങ്ങളിൽ ഇല നനയുന്ന രീതിയിലുള്ള ജലസേചനം ഒഴിവാക്കുക.",
                "രോഗം ബാധിച്ച താഴത്തെ ഇലകൾ സുരക്ഷിതമായി നീക്കം ചെയ്ത് KVK വിദഗ്ധരുമായി സ്ഥിരീകരിച്ച ശേഷം മാത്രം ചികിത്സ നടത്തുക.",
            ],
            "prevention": [
                "മണ്ണ് തെറിക്കാതിരിക്കാൻ പുതയിടലും ചെടികൾ തമ്മിൽ വായുസഞ്ചാരവും ഉറപ്പാക്കുക.",
                "രോഗവിമുക്തമായ വിത്തുകളും നടീൽ വസ്തുക്കളും ഉപയോഗിക്കുക.",
            ],
        },
    },
    "powdery_or_downy_fungal_coating": {
        "en": {
            "label": "Possible Surface Fungal Coating (Powdery / Downy Mildew Indicators)",
            "causes": [
                "Superficial powdery fungal colonies on upper leaf surfaces during warm dry-humid shifts",
                "Downy fungal sporulation on humid shaded undersides",
                "Dust residue or spray deposits (must be ruled out visually)",
            ],
            "steps": [
                "Check whether the whitish coating rubs off easily (powdery mildew) or appears on leaf undersides.",
                "Improve canopy ventilation and avoid excessive nitrogen fertilization.",
                "Consult a local Agricultural Officer for approved crop-specific biocontrol or safe fungicide guidance.",
            ],
            "prevention": [
                "Prune overcrowded shoots and avoid late-evening leaf wetting.",
                "Monitor shaded crop zones closely during high-humidity mornings.",
            ],
        },
        "hi": {
            "label": "संभावित सतही फफूंद परत (पाउडरी / डाउनी मिल्ड्यू संकेत)",
            "causes": [
                "गर्म व नम मौसम के बदलाव में ऊपरी सतह पर सफेद चूर्ण फफूंद",
                "छायादार निचली सतह पर नमी से होने वाला डाउनी मिल्ड्यू",
                "धूल या पुराने छिड़काव के अवशेष (दृष्टि से अलग जांचें)",
            ],
            "steps": [
                "जांचें कि सफेद परत हाथ से आसानी से पोंछी जा सकती है या निचली सतह पर है।",
                "पौधों के बीच हवा बढ़ाएं और अतिरिक्त नाइट्रोजन देने से बचें।",
                "फसल के अनुसार सुरक्षित जैविक नियंत्रण के लिए कृषि अधिकारी या KVK से सलाह लें।",
            ],
            "prevention": [
                "अत्यधिक घनी टहनियों की छंटाई करें और शाम को पत्तियां गीली न करें।",
                "उच्च नमी वाली सुबहों में छायादार हिस्सों की नियमित जांच करें।",
            ],
        },
        "ml": {
            "label": "സാധ്യമായ പൂപ്പൽ ആവരണം (പൗഡറി / ഡൗണി മിൽഡ്യൂ സൂചനകൾ)",
            "causes": [
                "ഇലയുടെ മുകളിൽ കാണുന്ന വെളുത്ത പൊടി പോലുള്ള പൗഡറി മിൽഡ്യൂ ഫംഗസ്",
                "തണലും ഈർപ്പവുമുള്ള ഇലയുടെ അടിഭാഗത്ത് കാണുന്ന ഡൗണി മിൽഡ്യൂ",
                "പൊടിയോ സ്പ്രേ അവശിഷ്ടങ്ങളോ (നേരിട്ട് പരിശോധിച്ചുറപ്പിക്കുക)",
            ],
            "steps": [
                "വെളുത്ത പാളി കൈകൊണ്ട് തുടച്ചാൽ മാറുന്നുണ്ടോ അതോ ഇലയുടെ അടിയിലാണോ എന്ന് പരിശോധിക്കുക.",
                "ചെടികൾക്ക് നല്ല വായുസഞ്ചാരം ഉറപ്പാക്കുകയും അമിത നൈട്രജൻ ഒഴിവാക്കുകയും ചെയ്യുക.",
                "അംഗീകൃത ജൈവനിയന്ത്രണത്തിനോ മരുന്നിനോ കൃഷി ഓഫീസറെ സമീപിക്കുക.",
            ],
            "prevention": [
                "തിങ്ങിനിറഞ്ഞ ശിഖരങ്ങൾ വെട്ടിമാറ്റി വൈകുന്നേരത്തെ ഇല നനയ്ക്കൽ ഒഴിവാക്കുക.",
                "ഈർപ്പം കൂടിയ പ്രഭാതങ്ങളിൽ തണലുള്ള ഭാഗങ്ങൾ നിരീക്ഷിക്കുക.",
            ],
        },
    },
    "moisture_or_pest_wilting_stress": {
        "en": {
            "label": "Possible Moisture, Vascular Wilt, or Chewing/Sucking Pest Stress",
            "causes": [
                "Prolonged moisture stress or vascular wilt restricting water movement",
                "Thrips, mite, or chewing pest damage causing bronzing, curling, or leaf holes",
                "Root damage from waterlogging or soil-borne pathogens",
            ],
            "steps": [
                "Check soil moisture 10–15 cm below the surface before irrigating.",
                "Inspect leaf undersides and shoot tips for mites, aphids, whiteflies, or caterpillars.",
                "If plants wilt despite moist soil, seek immediate KVK inspection for vascular/collar pathogens.",
            ],
            "prevention": [
                "Adopt drip or controlled basin irrigation and organic mulching.",
                "Install yellow/blue sticky traps for early sucking-pest monitoring.",
            ],
        },
        "hi": {
            "label": "संभावित नमी तनाव, उकठा (विल्ट) या कीट क्षति संकेत",
            "causes": [
                "लंबे समय का सूखा तनाव या संवहनी उकठा रोग जिससे पानी का प्रवाह रुकता है",
                "थ्रिप्स, माइट्स या पत्तियां खाने वाले कीटों से मुड़ना या छेद होना",
                "जलभराव या मिट्टी जनित रोग से जड़ क्षति",
            ],
            "steps": [
                "सिंचाई से पहले 10–15 सेमी गहराई पर मिट्टी की नमी जांचें।",
                "पत्तियों के नीचे और नई कलियों पर माइट्स, सफेद मक्खी या सुंडी की जांच करें।",
                "नमी होने पर भी पौधा मुरझाए तो तुरंत KVK विशेषज्ञ से जांच कराएं।",
            ],
            "prevention": [
                "ड्रिप या नियंत्रित सिंचाई और जैविक मल्चिंग अपनाएं।",
                "शुरुआती कीट निगरानी के लिए पीले/नीले स्टिकी ट्रैप लगाएं।",
            ],
        },
        "ml": {
            "label": "സാധ്യമായ ഈർപ്പക്കുറവ്, വാട്ടരോഗം അല്ലെങ്കിൽ കീട ആക്രമണ ലക്ഷണങ്ങൾ",
            "causes": [
                "വരൾച്ചാ സമ്മർദ്ദം അല്ലെങ്കിൽ സസ്യത്തിന്റെ ജലപ്രവാഹം തടസ്സപ്പെടുത്തുന്ന വാട്ടരോഗം",
                "തൃപ്സ്, മൈറ്റുകൾ, ഇലതീനി കീടങ്ങൾ എന്നിവ മൂലമുള്ള ഇല ചുരുളലും തുളകളും",
                "വെള്ളക്കെട്ട് അല്ലെങ്കിൽ മണ്ണിലെ രോഗാണുക്കൾ മൂലമുള്ള വേര് നാശം",
            ],
            "steps": [
                "നനയ്ക്കുന്നതിന് മുമ്പ് മണ്ണിന് 10–15 സെ.മീ താഴെ ഈർപ്പം പരിശോധിക്കുക.",
                "ഇലകളുടെ അടിവശത്തും തളിരുകളിലും മൈറ്റുകൾ, വെള്ളീച്ച, പുഴുക്കൾ എന്നിവയുണ്ടോ എന്ന് നോക്കുക.",
                "മണ്ണിൽ നനവുണ്ടായിട്ടും ചെടി വാടുന്നുണ്ടെങ്കിൽ ഉടൻ KVK ഉദ്യോഗസ്ഥനെ കാണിക്കുക.",
            ],
            "prevention": [
                "ഡ്രിപ്പ് ജലസേചനവും ജൈവ പുതയിടലും ഉപയോഗിക്കുക.",
                "കീടങ്ങളെ നേരത്തെ കണ്ടെത്താൻ മഞ്ഞ/നീല സ്റ്റിക്കി ട്രാപ്പുകൾ സ്ഥാപിക്കുക.",
            ],
        },
    },
}


async def read_upload_with_limit(upload: UploadFile, max_bytes: Optional[int] = None) -> bytes:
    """Stream an UploadFile in chunks and abort immediately with HTTP 413 if it exceeds max_bytes."""
    settings = get_settings()
    limit = max_bytes if max_bytes is not None else settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if upload.size is not None and upload.size > limit:
        raise HTTPException(
            status_code=413,
            detail=f"Image exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )
    chunks: list[bytes] = []
    total = 0
    chunk_size = 64 * 1024
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise HTTPException(
                status_code=413,
                detail=f"Image exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def save_clean_image_locally(safe_name: str, clean_jpeg_bytes: bytes) -> str:
    """Persist re-encoded JPEG bytes under UPLOAD_DIR and return the protected /api/files path."""
    settings = get_settings()
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    dest_path = upload_dir / safe_name
    dest_path.write_bytes(clean_jpeg_bytes)
    return f"/api/files/{safe_name}"


def validate_and_save_image(
    file_bytes: bytes,
    original_filename: str,
    content_type: Optional[str],
    *,
    save_local: bool = True,
) -> tuple[str, str, Image.Image, bytes]:
    """Validate upload size, MIME & extension, Pillow integrity, strip EXIF, and return clean JPEG bytes."""
    settings = get_settings()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(file_bytes) == 0:
        raise ValueError("Uploaded image file is empty.")
    if len(file_bytes) > max_bytes:
        raise ValueError(f"Image exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.")

    ext = Path(original_filename or "").suffix.lower()
    mime = (content_type or "").split(";")[0].strip().lower()
    if ext not in ALLOWED_EXTENSIONS or mime not in ALLOWED_MIME_TYPES:
        raise ValueError("Unsupported image format. Please upload a valid JPEG, PNG, or WebP photograph.")

    try:
        img_verify = Image.open(io.BytesIO(file_bytes))
        img_verify.verify()
        img = Image.open(io.BytesIO(file_bytes))
        if img.format not in {"JPEG", "PNG", "WEBP"}:
            raise ValueError("Unsupported image encoding.")
        img = ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
        clean_buf = io.BytesIO()
        img.save(clean_buf, format="JPEG", quality=90)
        clean_bytes = clean_buf.getvalue()
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Invalid or corrupted image file.") from exc

    safe_name = f"plant_{uuid.uuid4().hex}.jpg"
    file_path = save_clean_image_locally(safe_name, clean_bytes) if save_local else f"/api/files/{safe_name}"
    return safe_name, file_path, img, clean_bytes


def extract_visual_metrics(pil_img: Image.Image) -> dict[str, Any]:
    """Extract OpenCV HSV color, lesion contours, fungal coating, wilting texture, and pest-hole indicators."""
    rgb = np.asarray(pil_img)
    resized = cv2.resize(rgb, (384, 384), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(resized, cv2.COLOR_RGB2HSV)
    gray = cv2.cvtColor(resized, cv2.COLOR_RGB2GRAY)

    total_px = float(resized.shape[0] * resized.shape[1])

    green_mask = cv2.inRange(hsv, np.array([32, 35, 35]), np.array([90, 255, 255]))
    yellow_mask = cv2.inRange(hsv, np.array([16, 45, 70]), np.array([32, 255, 255]))
    brown_mask = cv2.inRange(hsv, np.array([5, 35, 20]), np.array([18, 255, 165]))
    white_mask = cv2.inRange(hsv, np.array([0, 0, 185]), np.array([179, 48, 255]))

    green_ratio = float(np.count_nonzero(green_mask)) / total_px
    yellow_ratio = float(np.count_nonzero(yellow_mask)) / total_px
    brown_ratio = float(np.count_nonzero(brown_mask)) / total_px
    white_ratio = float(np.count_nonzero(white_mask)) / total_px

    edges = cv2.Canny(gray, 80, 180)
    edge_density = float(np.count_nonzero(edges)) / total_px

    # Spot/lesion count via connected contours on combined necrotic/chlorotic regions
    lesion_mask = cv2.bitwise_or(brown_mask, yellow_mask)
    kernel = np.ones((3, 3), np.uint8)
    lesion_clean = cv2.morphologyEx(lesion_mask, cv2.MORPH_OPEN, kernel)
    contours, _ = cv2.findContours(lesion_clean, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    significant_spots = sum(1 for c in contours if 12 <= cv2.contourArea(c) <= 8000)
    spot_norm = min(significant_spots / 40.0, 1.0)

    # Wilting/curling texture irregularity & small dark pest-chew/stippling spots
    dark_puncture_mask = cv2.inRange(hsv, np.array([0, 0, 0]), np.array([179, 255, 38]))
    dark_punctures, _ = cv2.findContours(dark_puncture_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    pest_hole_candidates = sum(1 for c in dark_punctures if 8 <= cv2.contourArea(c) <= 900)

    sharpness_laplacian = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    mean_brightness = float(np.mean(gray))
    wilting_texture_index = round(min(edge_density * (1.0 - green_ratio + 0.3) * 100, 100.0), 1)

    return {
        "green_chlorophyll_pct": round(green_ratio * 100, 1),
        "yellow_chlorosis_pct": round(yellow_ratio * 100, 1),
        "brown_lesion_pct": round(brown_ratio * 100, 1),
        "white_surface_pct": round(white_ratio * 100, 1),
        "texture_edge_density": round(edge_density, 3),
        "detected_spot_clusters": int(significant_spots),
        "wilting_texture_index": wilting_texture_index,
        "pest_damage_indicators": int(pest_hole_candidates),
        "sharpness_score": round(sharpness_laplacian, 1),
        "mean_brightness": round(mean_brightness, 1),
        "image_quality_ok": sharpness_laplacian >= 25.0 and 35.0 <= mean_brightness <= 235.0,
        "_feature_vector": [
            green_ratio,
            yellow_ratio,
            brown_ratio,
            white_ratio,
            edge_density,
            spot_norm,
        ],
    }


def _calibrate_confidence(top_prob: float, quality_ok: bool) -> tuple[str, float]:
    """Never overclaim diagnostic certainty from a single photograph."""
    capped = min(max(top_prob, 0.25), 0.84)
    if not quality_ok:
        capped = min(capped, 0.49)
    if capped >= 0.50:
        return "medium", round(capped, 2)
    return "low", round(capped, 2)


def _format_detected_symptoms(metrics: dict[str, Any], language: str) -> list[str]:
    lang = language if language in ("en", "hi", "ml") else "en"
    out: list[str] = []
    if metrics["yellow_chlorosis_pct"] >= 10:
        out.append({
            "en": f"Leaf discoloration / yellowing (~{metrics['yellow_chlorosis_pct']}% of frame)",
            "hi": f"पत्तियों में पीलापन / रंग परिवर्तन (~{metrics['yellow_chlorosis_pct']}% क्षेत्र)",
            "ml": f"ഇലകളിൽ മഞ്ഞളിപ്പ് / നിറവ്യത്യാസം (~{metrics['yellow_chlorosis_pct']}% ഭാഗം)",
        }[lang])
    if metrics["brown_lesion_pct"] >= 6:
        out.append({
            "en": f"Dark/brown necrotic lesions (~{metrics['brown_lesion_pct']}% of frame)",
            "hi": f"गहरे/भूरे धब्बे व ऊतक क्षय (~{metrics['brown_lesion_pct']}% क्षेत्र)",
            "ml": f"കറുത്ത/തവിട്ട് പാടുകൾ (~{metrics['brown_lesion_pct']}% ഭാഗം)",
        }[lang])
    if metrics["white_surface_pct"] >= 10:
        out.append({
            "en": f"Pale/whitish fungal-like surface coating (~{metrics['white_surface_pct']}% of frame)",
            "hi": f"सफेद फफूंद जैसी सतही परत (~{metrics['white_surface_pct']}% क्षेत्र)",
            "ml": f"വെളുത്ത പൂപ്പൽ പോലുള്ള ആവരണം (~{metrics['white_surface_pct']}% ഭാഗം)",
        }[lang])
    if metrics["detected_spot_clusters"] >= 4:
        out.append({
            "en": f"{metrics['detected_spot_clusters']} distinct spot/lesion clusters detected",
            "hi": f"{metrics['detected_spot_clusters']} अलग-अलग धब्बे/घाव समूह पहचाने गए",
            "ml": f"{metrics['detected_spot_clusters']} പുള്ളി/പാട് സമൂഹങ്ങൾ കണ്ടെത്തി",
        }[lang])
    if metrics["pest_damage_indicators"] >= 6:
        out.append({
            "en": f"Possible pest stippling/perforation patterns ({metrics['pest_damage_indicators']} small dark zones)",
            "hi": f"संभावित कीट काटने/छेद जैसे संकेत ({metrics['pest_damage_indicators']} छोटे गहरे क्षेत्र)",
            "ml": f"കീടങ്ങളുടെ കടി/തുള പോലുള്ള ലക്ഷണങ്ങൾ ({metrics['pest_damage_indicators']} ചെറിയ പാടുകൾ)",
        }[lang])
    if not metrics["image_quality_ok"]:
        out.append({
            "en": "Low image sharpness or lighting — retaking in bright daylight is advised",
            "hi": "फोटो की स्पष्टता या रोशनी कम है — तेज दिन के उजाले में दोबारा फोटो लें",
            "ml": "ചിത്രത്തിന് വ്യക്തതയോ വെളിച്ചമോ കുറവാണ് — നല്ല പകൽ വെളിച്ചത്തിൽ വീണ്ടും എടുക്കുക",
        }[lang])
    if not out:
        out.append({
            "en": f"Predominantly green chlorophyll foliage (~{metrics['green_chlorophyll_pct']}%) with subtle texture variation",
            "hi": f"मुख्यतः हरी क्लोरोफिल पत्तियाँ (~{metrics['green_chlorophyll_pct']}%) और हल्का बनावट अंतर",
            "ml": f"പ്രധാനമായും പച്ച നിറമുള്ള ഇലകൾ (~{metrics['green_chlorophyll_pct']}%) നേരിയ വ്യതിയാനത്തോടെ",
        }[lang])
    return out


async def analyze_plant_image(
    db: Session,
    pil_img: Image.Image,
    image_filename: str,
    image_url: str,
    crop_name: str,
    affected_part: str,
    symptoms_text: str,
    language: str = "en",
    supabase_token: Optional[str] = None,
) -> dict[str, Any]:
    """Analyze plant photograph using OpenCV + Scikit-learn + optional Vision LLM + RAG."""
    from app.services.translation_service import (
        normalize_language_code,
        translate_from_english,
        translate_list_from_english,
    )

    req_lang = normalize_language_code(language)
    lang = req_lang if req_lang in ("en", "hi", "ml") else "en"
    metrics = extract_visual_metrics(pil_img)
    feat_vec = np.asarray([metrics.pop("_feature_vector")], dtype=np.float32)

    bundle = load_or_train_model()
    pipeline = bundle["pipeline"]
    labels = bundle["labels"]
    probs = pipeline.predict_proba(feat_vec)[0]
    best_idx = int(np.argmax(probs))
    predicted_key = labels[best_idx]
    top_prob = float(probs[best_idx])

    sym_lower = symptoms_text.lower()
    if any(k in sym_lower for k in ["yellow", "पील", "മഞ്ഞ"]) and metrics["yellow_chlorosis_pct"] >= 10:
        predicted_key = "chlorosis_nutrient_or_viral_stress"
    elif any(k in sym_lower for k in ["spot", "blight", "lesion", "brown", "black", "धब्ब", "പുള്ളി"]) and metrics["brown_lesion_pct"] >= 8:
        predicted_key = "necrotic_leaf_spot_or_blight"
    elif any(k in sym_lower for k in ["white", "powder", "mildew", "सफेद", "വെളു"]) and metrics["white_surface_pct"] >= 8:
        predicted_key = "powdery_or_downy_fungal_coating"
    elif any(k in sym_lower for k in ["wilt", "curl", "pest", "hole", "मुरझ", "कीट", "വാട്ട", "കീട"]):
        predicted_key = "moisture_or_pest_wilting_stress"

    guidance = CONDITION_GUIDANCE[predicted_key][lang]
    confidence_level, confidence_score = _calibrate_confidence(top_prob, metrics["image_quality_ok"])
    detected_symptoms = _format_detected_symptoms(metrics, lang)

    possible_condition = guidance["label"]
    possible_causes = list(guidance["causes"])
    next_steps = list(guidance["steps"])
    prevention = list(guidance["prevention"])
    analysis_mode = "opencv-sklearn-cv"

    settings = get_settings()
    rag_docs = retrieve_relevant_knowledge(
        db,
        f"{crop_name} {symptoms_text}",
        crop_hint=crop_name,
        limit=2,
        supabase_token=supabase_token,
    )
    rag_context = "\n".join(f"- {d['title']} ({d['source_name']}): {d['content'][:300]}" for d in rag_docs)

    if settings.AI_PROVIDER in ("auto", "gemini") and settings.GEMINI_API_KEY:
        try:
            from google import genai
            from google.genai import types

            buf = io.BytesIO()
            pil_img.save(buf, format="JPEG", quality=85)
            lang_label = get_language_display_name(req_lang)
            prompt = (
                f"Respond in {lang_label} for all user-facing values.\n"
                f"Analyze this {crop_name} ({affected_part}) plant image.\n"
                f"Farmer-reported symptoms: {symptoms_text}\n"
                f"OpenCV visual metrics: green={metrics['green_chlorophyll_pct']}%, yellow={metrics['yellow_chlorosis_pct']}%, "
                f"brown={metrics['brown_lesion_pct']}%, white={metrics['white_surface_pct']}%, spots={metrics['detected_spot_clusters']}, "
                f"wilting_index={metrics['wilting_texture_index']}, pest_indicators={metrics['pest_damage_indicators']}.\n"
                f"Grounded references:\n{rag_context}\n\n"
                "Rules: Never present this as a confirmed diagnosis. Never prescribe pesticide dosages. "
                "Return ONLY JSON: {\"possible_condition\": str, \"detected_symptoms\": [str], "
                "\"possible_causes\": [str], \"recommended_next_steps\": [str], \"prevention_guidance\": [str], "
                "\"confidence_level\": \"low\"|\"medium\"}."
            )
            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            res = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=[
                    types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"),
                    prompt,
                ],
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2),
            )
            m = re.search(r"\{.*\}", res.text or "", flags=re.DOTALL)
            if m:
                data = json.loads(m.group(0))
                if isinstance(data.get("possible_condition"), str):
                    possible_condition = strip_unsafe_markup(data["possible_condition"]) or possible_condition
                if isinstance(data.get("detected_symptoms"), list):
                    detected_symptoms = [strip_unsafe_markup(str(x)) for x in data["detected_symptoms"] if strip_unsafe_markup(str(x))] or detected_symptoms
                if isinstance(data.get("possible_causes"), list):
                    possible_causes = [strip_unsafe_markup(str(x)) for x in data["possible_causes"] if strip_unsafe_markup(str(x))] or possible_causes
                if isinstance(data.get("recommended_next_steps"), list):
                    next_steps = [strip_unsafe_markup(str(x)) for x in data["recommended_next_steps"] if strip_unsafe_markup(str(x))] or next_steps
                if isinstance(data.get("prevention_guidance"), list):
                    prevention = [strip_unsafe_markup(str(x)) for x in data["prevention_guidance"] if strip_unsafe_markup(str(x))] or prevention
                if data.get("confidence_level") in ("low", "medium"):
                    confidence_level = data["confidence_level"]
                analysis_mode = f"vision-gemini:{settings.GEMINI_MODEL}+opencv"
        except Exception:
            pass

    if analysis_mode == "opencv-sklearn-cv" and settings.AI_PROVIDER in ("auto", "groq") and settings.GROQ_API_KEY:
        try:
            import httpx

            lang_label = get_language_display_name(req_lang)
            prompt = (
                f"Respond strictly in {lang_label} for all string values.\n"
                f"Summarize visual plant screening for {crop_name} ({affected_part}).\n"
                f"Farmer symptoms: {symptoms_text or 'None provided'}\n"
                f"Measured OpenCV metrics: green={metrics['green_chlorophyll_pct']}%, yellow={metrics['yellow_chlorosis_pct']}%, "
                f"brown={metrics['brown_lesion_pct']}%, white={metrics['white_surface_pct']}%, spots={metrics['detected_spot_clusters']}, "
                f"wilting_index={metrics['wilting_texture_index']}, pest_indicators={metrics['pest_damage_indicators']}.\n"
                f"Initial CV class: {possible_condition}\n"
                f"ICAR/KVK references:\n{rag_context}\n\n"
                "Rules: Frame as possible condition only, never confirmed diagnosis, and never prescribe pesticide dosages.\n"
                'Return ONLY JSON: {"possible_condition": str, "detected_symptoms": [str], '
                '"possible_causes": [str], "recommended_next_steps": [str], "prevention_guidance": [str], '
                '"confidence_level": "low"|"medium"}.'
            )
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.GROQ_API_KEY}",
                        "Content-Type": "application/json",
                        "User-Agent": "KrishiAI-PlantDoctor/1.0",
                    },
                    json={
                        "model": settings.GROQ_MODEL,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.2,
                        "max_tokens": 900,
                        "response_format": {"type": "json_object"},
                    },
                )
            if resp.status_code == 200:
                raw_txt = (resp.json().get("choices") or [{}])[0].get("message", {}).get("content", "")
                cleaned = re.sub(r"<think>.*?</think>", "", raw_txt, flags=re.DOTALL).strip()
                m = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
                if m:
                    data = json.loads(m.group(0))
                    if isinstance(data.get("possible_condition"), str):
                        possible_condition = strip_unsafe_markup(data["possible_condition"]) or possible_condition
                    if isinstance(data.get("detected_symptoms"), list):
                        detected_symptoms = [strip_unsafe_markup(str(x)) for x in data["detected_symptoms"] if strip_unsafe_markup(str(x))] or detected_symptoms
                    if isinstance(data.get("possible_causes"), list):
                        possible_causes = [strip_unsafe_markup(str(x)) for x in data["possible_causes"] if strip_unsafe_markup(str(x))] or possible_causes
                    if isinstance(data.get("recommended_next_steps"), list):
                        next_steps = [strip_unsafe_markup(str(x)) for x in data["recommended_next_steps"] if strip_unsafe_markup(str(x))] or next_steps
                    if isinstance(data.get("prevention_guidance"), list):
                        prevention = [strip_unsafe_markup(str(x)) for x in data["prevention_guidance"] if strip_unsafe_markup(str(x))] or prevention
                    if data.get("confidence_level") in ("low", "medium"):
                        confidence_level = data["confidence_level"]
                    analysis_mode = f"cv+groq:{settings.GROQ_MODEL}"
        except Exception:
            pass

    expert_warning = EXPERT_WARNINGS[lang]
    if req_lang not in ("en", "hi", "ml"):
        if analysis_mode == "opencv-sklearn-cv":
            possible_condition = translate_from_english(possible_condition, req_lang)
            detected_symptoms = translate_list_from_english(detected_symptoms, req_lang)
            possible_causes = translate_list_from_english(possible_causes, req_lang)
            next_steps = translate_list_from_english(next_steps, req_lang)
            prevention = translate_list_from_english(prevention, req_lang)
        expert_warning = translate_from_english(expert_warning, req_lang)

    return {
        "crop_name": crop_name,
        "affected_part": affected_part,
        "symptoms_text": symptoms_text,
        "image_filename": image_filename,
        "image_url": image_url,
        "possible_condition": possible_condition,
        "confidence_level": confidence_level,
        "confidence_score": confidence_score,
        "visual_metrics": metrics,
        "detected_symptoms": detected_symptoms,
        "possible_causes": possible_causes,
        "recommended_next_steps": next_steps,
        "prevention_guidance": prevention,
        "expert_consultation_warning": expert_warning,
        "analysis_mode": analysis_mode,
    }
