"""Only server-selected messages reach the farmer. Never relay generated instructions."""
MESSAGES = {
    "name": (
        "What name should I use for your registration?",
        "രജിസ്ട്രേഷനായി നിങ്ങളുടെ പേര് പറയാമോ?",
        "पंजीकरण के लिए अपना नाम बताइए।",
    ),
    "village": ("Which village is your farm in?", "കൃഷിസ്ഥലം ഏത് ഗ്രാമത്തിലാണ്?",
                "आपका खेत किस गाँव में है?"),
    "acres": (
        "How many acres is your field? You can type SKIP.",
        "കൃഷിസ്ഥലം എത്ര ഏക്കറാണ്? ഒഴിവാക്കാൻ SKIP എന്ന് അയക്കാം.",
        "आपका खेत कितने एकड़ का है? चाहें तो SKIP लिखें।",
    ),
    "pending": (
        "After registration I'll continue this booking request: {equipment}, {date}, {time}.",
        "രജിസ്ട്രേഷനുശേഷം ഈ ബുക്കിംഗ് അപേക്ഷ തുടരാം: {equipment}, {date}, {time}.",
        "पंजीकरण के बाद इस बुकिंग का अनुरोध आगे बढ़ेगा: {equipment}, {date}, {time}।",
    ),
    "summary": (
        "Name: {name}\nVillage: {village}\nAcres: {acres}\nRegister with these details? Type YES or NO.",
        "പേര്: {name}\nഗ്രാമം: {village}\nഏക്കർ: {acres}\nരജിസ്റ്റർ ചെയ്യട്ടേ? YES അല്ലെങ്കിൽ NO എന്ന് അയക്കുക.",
        "नाम: {name}\nगाँव: {village}\nएकड़: {acres}\nपंजीकरण करें? YES या NO लिखें।",
    ),
    "registered": ("Your registration is complete.", "രജിസ്ട്രേഷൻ പൂർത്തിയായി.",
                   "आपका पंजीकरण हो गया है।"),
    "known": ("You are already registered.", "നിങ്ങൾ നേരത്തെ രജിസ്റ്റർ ചെയ്തിട്ടുണ്ട്.",
              "आपका पंजीकरण पहले ही हो चुका है।"),
    "cancelled": ("Registration cancelled.", "രജിസ്ട്രേഷൻ റദ്ദാക്കി.", "पंजीकरण रद्द कर दिया है।"),
    "equipment": ("Which equipment would you like to book?", "ഏത് യന്ത്രമാണ് ബുക്ക് ചെയ്യേണ്ടത്?",
                  "आप कौन सी मशीन बुक करना चाहते हैं?"),
    "date": ("Which date would you like? Please use YYYY-MM-DD.",
             "ഏത് തീയതിയാണ് വേണ്ടത്? YYYY-MM-DD എന്ന് അയക്കുക.",
             "किस तारीख के लिए चाहिए? YYYY-MM-DD में लिखें।"),
    "unavailable": (
        "That slot is unavailable. Which other date would you like?",
        "ആ സമയത്ത് ലഭ്യമല്ല. വേറെ ഏത് തീയതിയാണ് വേണ്ടത്?",
        "उस समय उपलब्ध नहीं है। कौन सी दूसरी तारीख ठीक रहेगी?",
    ),
    "booked": ("Booking confirmed for {date}. Reference: {ref}.",
               "{date} ലേക്കുള്ള ബുക്കിംഗ് സ്ഥിരീകരിച്ചു. നമ്പർ: {ref}.",
               "{date} की बुकिंग पक्की हो गई है। क्रमांक: {ref}।"),
    "unclear": (
        "I didn't understand that clearly. Could you repeat it or send it as text?",
        "വ്യക്തമായില്ല. വീണ്ടും പറയാമോ അല്ലെങ്കിൽ എഴുതി അയക്കാമോ?",
        "मुझे ठीक से समझ नहीं आया। कृपया दोबारा बोलें या लिखकर भेजें।",
    ),
    "help": (
        "I can help with registration or equipment booking. Which do you need? Type HUMAN for staff.",
        "രജിസ്ട്രേഷനോ യന്ത്രം ബുക്ക് ചെയ്യാനോ സഹായിക്കാം. ഏതാണ് വേണ്ടത്? ജീവനക്കാരന് HUMAN എന്ന് അയക്കുക.",
        "मैं पंजीकरण या मशीन बुकिंग में मदद कर सकता हूँ। क्या चाहिए? कर्मचारी के लिए HUMAN लिखें।",
    ),
    "handoff": (
        "Your message needs staff review. Please wait for the team before trying again.",
        "ജീവനക്കാർ നിങ്ങളുടെ സന്ദേശം പരിശോധിക്കണം. വീണ്ടും ശ്രമിക്കുന്നതിന് മുമ്പ് മറുപടിക്കായി കാത്തിരിക്കൂ.",
        "आपका संदेश कर्मचारी को देखना होगा। कृपया दोबारा कोशिश करने से पहले जवाब की प्रतीक्षा करें।",
    ),
}


def render(language, key, **values):
    return MESSAGES[key][("en", "ml", "hi").index(language)].format(**values)
