"""Curated grounded Indian agronomic knowledge base for RAG retrieval."""

AGRICULTURAL_KNOWLEDGE_CHUNKS = [
    {
        "slug": "pepper-yellow-leaves-overview",
        "title": "Black Pepper & Capsicum Yellowing (Chlorosis) Differential Diagnosis",
        "category": "plant_health",
        "crop": "Pepper",
        "region": "Kerala / Karnataka / South India",
        "source_name": "ICAR-Indian Institute of Spices Research (IISR) & KAU Package of Practices",
        "source_url": "https://spices.res.in",
        "content": (
            "Yellowing of leaves in black pepper or chili/capsicum plants can arise from multiple causes "
            "that look similar from a distance: (1) Waterlogging and Phytophthora foot rot or slow decline "
            "(root-knot nematode Meloidogyne / Radopholus damage), especially after heavy monsoon rain in poorly drained beds; "
            "(2) Nitrogen or magnesium deficiency — uniform yellowing starting on older lower leaves points toward nitrogen deficiency, "
            "whereas interveinal yellowing with green veins on older leaves suggests magnesium deficiency, and yellowing on young upper leaves "
            "can indicate iron/zinc micronutrient limitation or high soil pH; "
            "(3) Sucking pests (thrips, mites, aphids) or viral mosaic/leaf curl showing mottled yellow patterns and curling. "
            "Before applying any chemical, inspect whether yellowing begins on older or younger leaves, check collar/stem base for dark rot, "
            "check root galls, and inspect soil drainage. Ensure raised beds/drainage channels, remove severely rotted vines safely, apply well-decomposed "
            "compost enriched with Trichoderma harzianum as preventive biocontrol per KAU/IISR guidance, and consult the local Krishi Vigyan Kendra (KVK) "
            "or Agricultural Officer before any fungicide or nematicide application."
        ),
    },
    {
        "slug": "rice-leaf-blast-sheath-blight",
        "title": "Rice (Paddy) Leaf Blast & Sheath Blight Recognition and IPM",
        "category": "plant_health",
        "crop": "Rice",
        "region": "Pan-India",
        "source_name": "ICAR-National Rice Research Institute (NRRI) Advisory",
        "source_url": "https://icar-nrri.in",
        "content": (
            "Rice leaf blast (Magnaporthe oryzae) typically shows spindle-shaped lesions with greyish-white centers and brown margins, "
            "favored by high humidity (>85%), cool nights, dew, and excessive nitrogen fertilizer. Sheath blight shows oval greenish-grey lesions near the waterline. "
            "Preventive management includes avoiding excess urea top-dressing, maintaining proper plant spacing, removing grassy weed hosts on bunds, "
            "and using resistant varieties. Because bacterial leaf blight can resemble fungal streaks, confirm symptoms with a local KVK agronomist "
            "before selecting a recommended fungicide or bactericide."
        ),
    },
    {
        "slug": "tomato-blight-leaf-curl",
        "title": "Tomato Early Blight, Late Blight, and Leaf Curl Management",
        "category": "plant_health",
        "crop": "Tomato",
        "region": "Pan-India",
        "source_name": "ICAR-IIHR Bengaluru Vegetable Advisory",
        "source_url": "https://iihr.res.in",
        "content": (
            "Early blight (Alternaria) creates dark concentric-ring target spots on older lower tomato leaves, whereas late blight (Phytophthora infestans) "
            "causes water-soaked greenish-black patches with white fungal growth underneath in cool wet weather. Tomato Leaf Curl Virus (ToLCV), spread by whiteflies, "
            "causes upward leaf curling, stunting, and yellowing. Preventive actions include mulching to avoid soil splash, staking plants for airflow, "
            "installing yellow sticky traps for whitefly monitoring, avoiding overhead evening irrigation, and removing infected foliage early. "
            "Seek local KVK confirmation prior to chemical spray decisions."
        ),
    },
    {
        "slug": "banana-sigatoka-panama",
        "title": "Banana Leaf Spot (Sigatoka) and Fusarium Wilt Indicators",
        "category": "plant_health",
        "crop": "Banana",
        "region": "Tamil Nadu / Kerala / Maharashtra / Gujarat",
        "source_name": "ICAR-National Research Centre for Banana (NRCB)",
        "source_url": "https://nrcb.res.in",
        "content": (
            "Yellow Sigatoka starts as pale yellow streaks parallel to leaf veins that turn brown/black with yellow halos, reducing photosynthetic leaf area. "
            "Fusarium (Panama) wilt shows progressive yellowing of older outer leaf margins moving inward and vascular browning inside the pseudostem. "
            "Management relies on clean tissue-culture suckers, proper drainage, removing heavily spotted dried leaves, balanced potassium nutrition, "
            "and consulting an agricultural officer if internal pseudostem discoloration is suspected."
        ),
    },
    {
        "slug": "wheat-yellow-rust-management",
        "title": "Wheat Yellow (Stripe) Rust Monitoring & Cool Weather Care",
        "category": "plant_health",
        "crop": "Wheat",
        "region": "Punjab / Haryana / Uttar Pradesh / Bihar",
        "source_name": "ICAR-Indian Institute of Wheat and Barley Research (IIWBR)",
        "source_url": "https://iiwbr.icar.gov.in",
        "content": (
            "Yellow rust (Puccinia striiformis) appears as linear rows of bright yellow-orange powdery pustules along leaf veins during cool humid winter mornings. "
            "Farmers should inspect shaded lower fields near tree lines early in January–February, avoid unnecessary nitrogen excess, "
            "and contact their district Krishi Vigyan Kendra immediately on spotting yellow dust on fingers when rubbing leaves so recommended resistant-area "
            "protocols can be verified."
        ),
    },
    {
        "slug": "soil-health-card-npk-ph",
        "title": "Soil Health Card Testing & Integrated Nutrient Management (INM)",
        "category": "soil_nutrition",
        "crop": "General",
        "region": "Pan-India",
        "source_name": "Department of Agriculture & Farmers Welfare - Soil Health Card Portal",
        "source_url": "https://soilhealth.dac.gov.in",
        "content": (
            "Accurate fertilizer dosages cannot be safely prescribed without a soil test measuring pH, electrical conductivity (EC), organic carbon (OC), "
            "and available Nitrogen (N), Phosphorus (P), and Potassium (K). General Indian Soil Health Card reference bands: Organic Carbon <0.5% is low; "
            "Available N <280 kg/ha is low, 280–560 medium, >560 high; Available P <10 kg/ha is low, 10–25 medium, >25 high; "
            "Available K <108 kg/ha is low, 108–280 medium, >280 high. Acidic soils (pH <5.5) commonly benefit from agricultural lime after lime-requirement testing, "
            "while sodic/alkaline soils (pH >8.5) require gypsum and organic matter evaluation. Combine farmyard manure (FYM) or vermicompost with split nutrient application."
        ),
    },
    {
        "slug": "weather-irrigation-drainage",
        "title": "Monsoon, Heavy Rain & Heatwave Irrigation Scheduling",
        "category": "weather_advisory",
        "crop": "General",
        "region": "Pan-India",
        "source_name": "India Meteorological Department (IMD) Gramin Krishi Mausam Sewa (GKMS)",
        "source_url": "https://mausam.imd.gov.in",
        "content": (
            "When >60% rain probability or >20 mm rainfall is forecast within 48 hours, postpone scheduled irrigation and fertilizer/pesticide spraying "
            "to prevent nutrient leaching, spray wash-off, and root-zone waterlogging. Ensure field drainage bunds are cleared prior to heavy rain events. "
            "During heat stress (>38°C) and low humidity, irrigate early morning or late evening to reduce evaporation loss, and apply organic crop-residue mulch "
            "to conserve soil moisture and moderate root temperature."
        ),
    },
    {
        "slug": "cotton-bollworm-whitefly-ipm",
        "title": "Cotton Sucking Pests & Bollworm Integrated Pest Management",
        "category": "plant_health",
        "crop": "Cotton",
        "region": "Maharashtra / Gujarat / Telangana / Punjab",
        "source_name": "ICAR-Central Institute for Cotton Research (CICR)",
        "source_url": "https://cicr.org.in",
        "content": (
            "Yellowing, upward curling, or sticky honeydew on cotton leaves often indicates whitefly, jassids, or aphids. "
            "Use pheromone traps for pink bollworm monitoring, avoid indiscriminate synthetic pyrethroid sprays early in the season which destroy natural predators, "
            "maintain field sanitation, and verify Economic Threshold Levels (ETL) with a local agricultural extension officer before pesticide application."
        ),
    },
    {
        "slug": "coconut-nutrient-bud-rot",
        "title": "Coconut Crown Yellowing, Button Shedding & Bud Rot Prevention",
        "category": "plant_health",
        "crop": "Coconut",
        "region": "Kerala / Tamil Nadu / Karnataka / Andhra Pradesh",
        "source_name": "ICAR-Central Plantation Crops Research Institute (CPCRI)",
        "source_url": "https://cpcri.gov.in",
        "content": (
            "Yellowing of outer coconut fronds can result from summer drought stress, potassium/magnesium deficiency, root wilt, or red palm weevil damage. "
            "Wilting and yellowing of the central spindle leaf during monsoon may signal Phytophthora bud rot. "
            "Maintain summer basin mulching with coconut husks, ensure drainage during rains, and seek local KVK or CPCRI palm health inspection for spindle rot."
        ),
    },
    {
        "slug": "onion-purple-blotch-storage",
        "title": "Onion Purple Blotch, Stemphylium Blight & Bulb Storage Care",
        "category": "plant_health",
        "crop": "Onion",
        "region": "Maharashtra / Karnataka / Madhya Pradesh / Gujarat",
        "source_name": "ICAR-Directorate of Onion and Garlic Research (DOGR)",
        "source_url": "https://dogr.icar.gov.in",
        "content": (
            "Purple blotch causes sunken purplish lesions with yellow halos on onion leaves, often following thrips injury and high humidity. "
            "Raised bed planting, wide spacing, avoiding excessive nitrogen, checking thrips infestation, and halting irrigation 10-15 days before harvest improve bulb neck curing and storage shelf life."
        ),
    },
    {
        "slug": "potato-late-blight-earthing",
        "title": "Potato Late Blight Prevention & Tuber Earthing-Up Practices",
        "category": "plant_health",
        "crop": "Potato",
        "region": "Uttar Pradesh / West Bengal / Bihar / Punjab",
        "source_name": "ICAR-Central Potato Research Institute (CPRI)",
        "source_url": "https://cpri.icar.gov.in",
        "content": (
            "Potato late blight develops rapidly under cloudy, cool (10-20°C), humid weather with dark water-soaked blotches and white downy sporulation underneath leaves. "
            "Plant disease-free seed tubers, perform proper earthing up at 25-30 days after planting to shield tubers from spore wash-down, monitor IMD weather advisories, and contact KVK immediately upon early leaf lesions."
        ),
    },
    {
        "slug": "sugarcane-red-rot-ratoon",
        "title": "Sugarcane Red Rot Screening & Sett Treatment Protocol",
        "category": "plant_health",
        "crop": "Sugarcane",
        "region": "Uttar Pradesh / Maharashtra / Karnataka / Tamil Nadu",
        "source_name": "ICAR-Sugarcane Breeding Institute (SBI)",
        "source_url": "https://sugarcane.icar.gov.in",
        "content": (
            "Red rot in sugarcane leads to yellowing and drying of third and fourth leaves from the top, and split stalks show reddened pith with white cross-bands and alcoholic odor. "
            "Select disease-free seed setts from certified nurseries, avoid ratooning infected fields, clear stagnant water, and consult your local agricultural officer on Trichoderma sett treatment."
        ),
    },
    {
        "slug": "maize-fall-armyworm-ipm",
        "title": "Maize Fall Armyworm Scouting & Early Whorl IPM",
        "category": "plant_health",
        "crop": "Maize",
        "region": "Karnataka / Madhya Pradesh / Bihar / Rajasthan",
        "source_name": "ICAR-Indian Institute of Maize Research (IIMR)",
        "source_url": "https://iimr.icar.gov.in",
        "content": (
            "Fall armyworm damage appears as papery window-pane feeding and ragged whorl holes filled with moist sawdust-like frass in young maize plants. "
            "Early sowing, pheromone traps for moth monitoring, conserving predatory wasps/earwigs, and sand-lime whorl application or KVK-verified biopesticides help protect yields early before tassels emerge."
        ),
    },
    {
        "slug": "soybean-yellow-mosaic-weed",
        "title": "Soybean Yellow Mosaic Virus & Critical Weed-Free Management",
        "category": "crop_management",
        "crop": "Soybean",
        "region": "Madhya Pradesh / Maharashtra / Rajasthan",
        "source_name": "ICAR-Indian Institute of Soybean Research (IISR Indore)",
        "source_url": "https://iisrindore.icar.gov.in",
        "content": (
            "Soybean Mungbean Yellow Mosaic Virus transmitted by whiteflies creates bright yellow-green mottling on young leaves. "
            "Use resistant varieties, install yellow sticky traps to monitor whiteflies, remove early infected volunteer plants, maintain balanced sulphur and phosphorus nutrition, and keep fields weed-free during the first 35-45 days."
        ),
    },
    {
        "slug": "groundnut-tikka-gypsum",
        "title": "Groundnut Tikka Leaf Spot & Pegging-Stage Calcium/Gypsum Care",
        "category": "soil_nutrition",
        "crop": "Groundnut",
        "region": "Gujarat / Andhra Pradesh / Tamil Nadu / Rajasthan",
        "source_name": "ICAR-Directorate of Groundnut Research (DGR)",
        "source_url": "https://dgr.icar.gov.in",
        "content": (
            "Groundnut crops require adequate Calcium and Sulphur at the pegging and pod-filling stages (around 35-45 days after sowing) to avoid empty 'pops' pods. "
            "Early and late Tikka leaf spots cause dark necrotic lesions; practice crop rotation with cereals and verify soil gypsum and foliar management with local KVK."
        ),
    },
    {
        "slug": "pulses-chickpea-wilt-rhizobium",
        "title": "Chickpea & Pigeonpea Wilt Avoidance & Rhizobium Seed Inoculation",
        "category": "crop_management",
        "crop": "Chickpea",
        "region": "Madhya Pradesh / Uttar Pradesh / Maharashtra / Rajasthan",
        "source_name": "ICAR-Indian Institute of Pulses Research (IIPR)",
        "source_url": "https://iipr.icar.gov.in",
        "content": (
            "Fusarium wilt in chickpea or pigeonpea causes sudden drooping of petioles and root xylem browning. "
            "Seed treatment with Rhizobium and Trichoderma viride biofertilizer improves nodulation and root vigor while crop rotation, raised ridges in heavy black soil, and avoiding excess standing water curb wilt losses."
        ),
    },
    {
        "slug": "drip-irrigation-fertigation",
        "title": "Micro-Irrigation Scheduling, Soil Moisture & Water Saving",
        "category": "weather_advisory",
        "crop": "General",
        "region": "Pan-India",
        "source_name": "National Mission on Micro Irrigation & ICAR Water Management",
        "source_url": "https://pmksy.gov.in",
        "content": (
            "Pairing daily reference evapotranspiration (ET0) and topsoil moisture monitoring prevents both drought stress and root hypoxia from over-watering. "
            "Drip and sprinkler systems reduce evaporation losses by 30-50%, keep foliage dry to limit fungal foliar diseases, and allow precise split nutrient scheduling when guided by Soil Health Card values."
        ),
    },
    {
        "slug": "organic-compost-soil-carbon",
        "title": "Rebuilding Soil Organic Carbon with Compost, Green Manure & Biofertilizers",
        "category": "soil_nutrition",
        "crop": "General",
        "region": "Pan-India",
        "source_name": "ICAR-Indian Institute of Soil Science (IISS Bhopal)",
        "source_url": "https://iiss.icar.gov.in",
        "content": (
            "Low Soil Organic Carbon (<0.5%) lowers water retention and fertilizer efficiency across Indian soils. "
            "Incorporating well-decomposed farmyard manure (FYM), vermicompost, green manure crops (dhaincha or sunhemp ploughed in before flowering), Azotobacter, and Phosphate Solubilizing Bacteria (PSB) steadily improves soil structure and microbial health."
        ),
    },
    {
        "slug": "millets-bajra-jowar-dryland",
        "title": "Dryland Millet Agronomy (Bajra, Jowar & Ragi): Soil Moisture & IPM",
        "category": "crop_management",
        "crop": "Millets",
        "region": "Deccan & Semi-Arid India",
        "source_name": "ICAR-Indian Institute of Millets Research (IIMR Hyderabad)",
        "source_url": "https://www.millets.res.in",
        "content": (
            "Pearl millet (Bajra), Sorghum (Jowar), and Finger millet (Ragi) stabilize yields in rainfed 350-750 mm zones using compartment bunding and seed-drill line sowing. "
            "Treat seeds with biofertilizers and keep fields clean of Striga weed early; use pheromone monitoring for shoot fly and avoid stagnant moisture during grain fill."
        ),
    },
    {
        "slug": "potato-late-blight-frost",
        "title": "Potato Late Blight (Phytophthora infestans) & Frost Protection",
        "category": "disease_management",
        "crop": "Potato",
        "region": "North & Hill States",
        "source_name": "ICAR-Central Potato Research Institute (CPRI Shimla)",
        "source_url": "https://cpri.icar.gov.in",
        "content": (
            "Cool humid foggy weather (10-20 C with >85% humidity) triggers rapid Late Blight lesions on potato foliage and tubers. "
            "Use certified healthy seed tubers, maintain high earthing-up ridges to protect tubers from spores and frost, apply light sprinkler irrigation before clear frost nights, and consult KVK immediately at the first water-soaked leaf spot."
        ),
    },
    {
        "slug": "turmeric-ginger-rhizome-rot",
        "title": "Turmeric & Ginger Soft Rhizome Rot Drainage & Biocontrol",
        "category": "disease_management",
        "crop": "Turmeric",
        "region": "South, East & Northeast India",
        "source_name": "ICAR-Indian Institute of Spices Research (IISR Kozhikode)",
        "source_url": "https://www.spices.res.in",
        "content": (
            "Waterlogged raised beds favor Pythium soft rot of ginger and turmeric rhizomes, seen first as yellowing lower leaf margins collapsing near the collar. "
            "Construct deep inter-bed monsoon drainage channels, select plump disease-free mother rhizomes cured with Trichoderma harzianum and solarized mulch, and avoid spreading stagnant runoff."
        ),
    },
    {
        "slug": "pulses-pod-borer-ipm",
        "title": "Pigeonpea (Arhar/Tur) & Chickpea Integrated Pod Borer Management",
        "category": "pest_management",
        "crop": "Pulses",
        "region": "Central, West & North India",
        "source_name": "ICAR-Indian Institute of Pulses Research (IIPR Kanpur)",
        "source_url": "https://iipr.icar.gov.in",
        "content": (
            "Helicoverpa armigera gram pod borer threatens pigeonpea and chickpea during budding and pod formation. "
            "Install T-shaped bird perches (15-20 per acre) and pheromone traps at flowering to track moth activity, intercrop with sorghum or marigold border rows, and apply need-based biocontrol (HaNPV or neem seed kernel extract) as advised by local KVK officers."
        ),
    },
    {
        "slug": "drip-fertigation-efficiency",
        "title": "Precision Micro-Irrigation & Split Nutrient Fertigation Guidelines",
        "category": "irrigation_management",
        "crop": "General",
        "region": "Pan-India",
        "source_name": "ICAR-Indian Institute of Water Management (IIWM) & PMKSY",
        "source_url": "https://iiwm.icar.gov.in",
        "content": (
            "Drip and micro-sprinkler systems reduce water losses by 30-50% compared to flood irrigation while lowering weed pressure. "
            "Schedule shorter morning irrigation pulses aligned with soil moisture and ET0 demand, flush laterals monthly to prevent emitter clogging, and split Soil Health Card nutrient doses across vegetative and reproductive stages."
        ),
    },
    {
        "slug": "post-harvest-grain-storage",
        "title": "Safe Post-Harvest Drying, Moisture Check & Hermetic Grain Storage",
        "category": "post_harvest",
        "crop": "Grains & Pulses",
        "region": "Pan-India",
        "source_name": "ICAR-CIPHET Ludhiana",
        "source_url": "https://ciphet.icar.gov.in",
        "content": (
            "Storing paddy, wheat, or pulses above 12% seed moisture encourages Aspergillus aflatoxins, insect weevils, and sharp mandi price deductions. "
            "Sun-dry grain on clean tarpaulins to <=12% moisture (<=10% for oilseeds), clean and sun-expose reused sacks or store in triple-layer hermetic PICS bags raised off damp walls."
        ),
    },
]
