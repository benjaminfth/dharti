"""Only server-selected messages reach the farmer. Never relay generated instructions."""
EQUIPMENT_LABELS = {
    "tractor_rotavator": ("Tractor + Rotavator", "ട്രാക്ടറും റൊട്ടവേറ്ററും", "ट्रैक्टर और रोटावेटर"),
    "seed_drill": ("Seed Drill (with Tractor)", "സീഡ് ഡ്രിൽ (ട്രാക്ടറുമായി)", "ट्रैक्टर और सीड ड्रिल"),
    "combine_harvester": ("Combine Harvester", "കമ്പൈൻ ഹാർവെസ്റ്റർ", "कंबाइन हार्वेस्टर"),
    "straw_reaper": ("Straw Reaper", "സ്ട്രോ റീപ്പർ", "स्ट्रॉ रीपर"),
    "small_tools": ("Small Tool", "ചെറിയ ഉപകരണം", "छोटे उपकरण"),
}

UNIT_LABELS = {
    "hour": ("hour", "മണിക്കൂർ", "घंटा"),
    "acre": ("acre", "ഏക്കർ", "एकड़"),
    "day": ("day", "ദിവസം", "दिन"),
}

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
    "booking_acres": (
        "How many acres is your field so we can prepare this booking?",
        "ഈ ബുക്കിംഗിനായി നിങ്ങളുടെ കൃഷിസ്ഥലം എത്ര ഏക്കറാണെന്ന് പറയാമോ?",
        "इस बुकिंग के लिए आपका खेत कितने एकड़ का है?",
    ),
    "pending": (
        "After registration I'll ask you to confirm this booking request: {equipment}, {date}, {time}.",
        "രജിസ്ട്രേഷനുശേഷം ഈ ബുക്കിംഗ് അപേക്ഷ സ്ഥിരീകരിക്കാം: {equipment}, {date}, {time}.",
        "पंजीकरण के बाद इस बुकिंग की पुष्टि की जाएगी: {equipment}, {date}, {time}।",
    ),
    "summary": (
        "Name: {name}\nVillage: {village}\nAcres: {acres}\nRegister with these details? Type YES or NO.",
        "പേര്: {name}\nഗ്രാമം: {village}\nഏക്കർ: {acres}\nരജിസ്റ്റർ ചെയ്യട്ടേ? YES അല്ലെങ്കിൽ NO എന്ന് അയക്കുക.",
        "नाम: {name}\nगाँव: {village}\nएकड़: {acres}\nपंजीकरण करें? YES या NO लिखें।",
    ),
    "booking_summary": (
        "Please confirm your booking request:\n"
        "• Equipment: {equipment}\n"
        "• Date: {date}\n"
        "• Time: {time} IST\n"
        "• Duration: {duration}{extra}\n"
        "• Rate: {rate}\n"
        "Availability: Available\n\n"
        "Reply YES to confirm booking, NO to cancel, or tell me what to change (voice or text).",
        "ഈ ബുക്കിംഗ് വിവരങ്ങൾ ശരിയാണോ എന്ന് സ്ഥിരീകരിക്കുക:\n"
        "• യന്ത്രം: {equipment}\n"
        "• തീയതി: {date}\n"
        "• സമയം: {time} IST\n"
        "• സമയം ദൈർഘ്യം: {duration}{extra}\n"
        "• നിരക്ക്: {rate}\n"
        "ലഭ്യത: ലഭ്യമാണ്\n\n"
        "സ്ഥിരീകരിക്കാൻ YES എന്നും റദ്ദാക്കാൻ NO എന്നും അയക്കുക, അല്ലെങ്കിൽ മാറ്റേണ്ട കാര്യം പറയുക.",
        "कृपया अपनी बुकिंग की पुष्टि करें:\n"
        "• मशीन: {equipment}\n"
        "• तारीख: {date}\n"
        "• समय: {time} IST\n"
        "• अवधि: {duration}{extra}\n"
        "• दर: {rate}\n"
        "उपलब्धता: उपलब्ध है\n\n"
        "पक्की करने के लिए YES लिखें, रद्द करने के लिए NO लिखें, या कोई बदलाव बोलकर/लिखकर भेजें।",
    ),
    "registered": ("Your registration is complete.", "രജിസ്ട്രേഷൻ പൂർത്തിയായി.",
                   "आपका पंजीकरण हो गया है।"),
    "known": ("You are already registered.", "നിങ്ങൾ നേരത്തെ രജിസ്റ്റർ ചെയ്തിട്ടുണ്ട്.",
              "आपका पंजीकरण पहले ही हो चुका है।"),
    "cancelled": ("Registration cancelled.", "രജിസ്ട്രേഷൻ റദ്ദാക്കി.", "पंजीकरण रद्द कर दिया है।"),
    "booking_cancelled": (
        "Booking request cancelled. No reservation was made.",
        "ബുക്കിംഗ് അപേക്ഷ റദ്ദാക്കി. ഒരു റിസർവേഷനും ചെയ്തിട്ടില്ല.",
        "बुकिंग अनुरोध रद्द कर दिया गया है। कोई बुकिंग नहीं की गई।",
    ),
    "equipment": ("Which equipment would you like to book? (Tractor + Rotavator, Seed Drill, Combine Harvester, Straw Reaper, or Small Tools)",
                  "ഏത് യന്ത്രമാണ് ബുക്ക് ചെയ്യേണ്ടത്? (റൊട്ടവേറ്റർ, സീഡ് ഡ്രിൽ, കമ്പൈൻ ഹാർവെസ്റ്റർ, സ്ട്രോ റീപ്പർ, അല്ലെങ്കിൽ ചെറിയ ഉപകരണങ്ങൾ)",
                  "आप कौन सी मशीन बुक करना चाहते हैं? (रोटावेटर, सीड ड्रिल, कंबाइन हार्वेस्टर, स्ट्रॉ रीपर, या छोटे उपकरण)"),
    "tool_type": (
        "Which small tool do you need: Sprayer (SPR) or Water Pump (PMP)?",
        "ഏത് ചെറിയ ഉപകരണമാണ് വേണ്ടത്: സ്പ്രെയർ (SPR) അതോ വാട്ടർ പമ്പ് (PMP)?",
        "कौन सा छोटा उपकरण चाहिए: स्प्रेयर (SPR) या वॉटर पंप (PMP)?",
    ),
    "date": ("Which date would you like? Please say tomorrow, a weekday, or YYYY-MM-DD.",
             "ഏത് തീയതിയാണ് വേണ്ടത്? നാളെ, ആഴ്ചയിലെ ദിവസം, അല്ലെങ്കിൽ YYYY-MM-DD എന്ന് പറയുക.",
             "किस तारीख के लिए चाहिए? कल, सप्ताह का दिन, या YYYY-MM-DD में बताइए।"),
    "past_time": (
        "That date and time has already passed. Please choose a future date or time.",
        "ആ തീയതിയും സമയവും കഴിഞ്ഞുപോയി. വരാനിരിക്കുന്ന ഒരു തീയതി അല്ലെങ്കിൽ സമയം തിരഞ്ഞെടുക്കുക.",
        "वह तारीख और समय बीत चुका है। कृपया आने वाली तारीख या समय बताइए।",
    ),
    "unavailable": (
        "That slot is unavailable. Which other date or time would you like?",
        "ആ സമയത്ത് ലഭ്യമല്ല. വേറെ ഏത് തീയതി അല്ലെങ്കിൽ സമയമാണ് വേണ്ടത്?",
        "उस समय मशीन उपलब्ध नहीं है। कौन सी दूसरी तारीख या समय ठीक रहेगा?",
    ),
    "unavailable_suggest": (
        "Sorry, that equipment is already booked for that period.{suggestion}\n"
        "Please reply with another date/time or different equipment.",
        "ക്ഷമിക്കണം, ആ സമയത്ത് ആ യന്ത്രം ലഭ്യമല്ല.{suggestion}\n"
        "മറ്റൊരു തീയതി/സമയം അല്ലെങ്കിൽ മറ്റൊരു യന്ത്രം തിരഞ്ഞെടുക്കുക.",
        "माफ़ कीजिए, उस समय यह मशीन पहले से बुक है।{suggestion}\n"
        "कृपया कोई दूसरी तारीख/समय या दूसरी मशीन बताइए।",
    ),
    "booked": ("Booking confirmed for {date}. Reference: {ref}.",
               "{date} ലേക്കുള്ള ബുക്കിംഗ് സ്ഥിരീകരിച്ചു. നമ്പർ: {ref}.",
               "{date} की बुकिंग पक्की हो गई है। क्रमांक: {ref}।"),
    "booked_detail": (
        "Booking confirmed!\n"
        "• Reference: #{ref}\n"
        "• Equipment: {equipment}\n"
        "• Date: {date}\n"
        "• Time: {time} IST\n"
        "• Duration: {duration}\n"
        "• Rate: {rate}{unit_code}",
        "ബുക്കിംഗ് സ്ഥിരീകരിച്ചു!\n"
        "• നമ്പർ: #{ref}\n"
        "• യന്ത്രം: {equipment}\n"
        "• തീയതി: {date}\n"
        "• സമയം: {time} IST\n"
        "• സമയം ദൈർഘ്യം: {duration}\n"
        "• നിരക്ക്: {rate}{unit_code}",
        "बुकिंग पक्की हो गई है!\n"
        "• संदर्भ: #{ref}\n"
        "• मशीन: {equipment}\n"
        "• तारीख: {date}\n"
        "• समय: {time} IST\n"
        "• अवधि: {duration}\n"
        "• दर: {rate}{unit_code}",
    ),
    "unclear": (
        "I didn't understand that clearly. Could you repeat your voice message or send it as text?",
        "വ്യക്തമായില്ല. വീണ്ടും പറയാമോ അല്ലെങ്കിൽ എഴുതി അയക്കാമോ?",
        "मुझे ठीक से समझ नहीं आया। कृपया दोबारा बोलें या लिखकर भेजें।",
    ),
    "help": (
        "Hello! Welcome to Dharti Farmer Services.\n\n"
        "How can we help you today?\n\n"
        "You can use our WhatsApp service to:\n"
        "• Enquire about available agricultural equipment.\n"
        "• Request equipment bookings.\n"
        "• Check equipment availability.\n"
        "• Get assistance with our services.\n\n"
        "Available equipment:\n"
        "• Tractor + Rotavator\n"
        "• Seed Drill (with Tractor)\n"
        "• Combine Harvester\n"
        "• Straw Reaper\n"
        "• Small Tools (Sprayer / Water Pump)\n\n"
        "Simply send us a voice message (or text) describing what you need — equipment, date, time, and duration — and we'll process your request! Type HUMAN anytime for staff.",
        "നമസ്കാരം! ധർത്തി കർഷക സേവനങ്ങളിലേക്ക് സ്വാഗതം.\n\n"
        "ഇന്ന് ഞങ്ങൾ നിങ്ങളെ എങ്ങനെ സഹായിക്കാം?\n\n"
        "ഈ വാട്ട്‌സ്ആപ്പ് സേവനം ഉപയോഗിച്ച് നിങ്ങൾക്ക്:\n"
        "• ലഭ്യമായ കാർഷിക യന്ത്രങ്ങളെക്കുറിച്ച് അന്വേഷിക്കാം.\n"
        "• യന്ത്രങ്ങൾ ബുക്ക് ചെയ്യാം.\n"
        "• ലഭ്യത പരിശോധിക്കാം.\n"
        "• സേവനങ്ങളിൽ സഹായം നേടാം.\n\n"
        "ലഭ്യമായ യന്ത്രങ്ങൾ: റൊട്ടവേറ്റർ, സീഡ് ഡ്രിൽ, കമ്പൈൻ ഹാർവെസ്റ്റർ, സ്ട്രോ റീപ്പർ, ചെറിയ ഉപകരണങ്ങൾ (സ്പ്രെയർ / വാട്ടർ പമ്പ്).\n\n"
        "നിങ്ങൾക്ക് ആവശ്യമുള്ള യന്ത്രം, തീയതി, സമയം എന്നിവ പറഞ്ഞ് ഒരു വോയിസ് സന്ദേശം അയച്ചാൽ മതി! ജീവനക്കാർക്കായി HUMAN എന്ന് അയക്കുക.",
        "नमस्ते! धरती किसान सेवाओं में आपका स्वागत है।\n\n"
        "आज हम आपकी क्या मदद कर सकते हैं?\n\n"
        "आप इस व्हाट्सएप सेवा से:\n"
        "• उपलब्ध कृषि मशीनों की जानकारी ले सकते हैं।\n"
        "• मशीन की बुकिंग का अनुरोध कर सकते हैं।\n"
        "• मशीन की उपलब्धता जांच सकते हैं।\n"
        "• हमारी सेवाओं में सहायता प्राप्त कर सकते हैं।\n\n"
        "उपलब्ध मशीनें: ट्रैक्टर + रोटावेटर, सीड ड्रिल, कंबाइन हार्वेस्टर, स्ट्रॉ रीपर, छोटे उपकरण (स्प्रेयर / वॉटर पंप)।\n\n"
        "बस एक वॉइस मैसेज (या टेक्स्ट) भेजकर बताइए कि आपको कौन सी मशीन, किस तारीख, समय और कितनी अवधि के लिए चाहिए! कर्मचारी से बात करने के लिए HUMAN लिखें।",
    ),
    "greeting_active": (
        "You have a pending request in progress. Please reply YES to confirm, NO to cancel, or send any correction (voice or text).",
        "നിങ്ങളുടെ ഒരു അപേക്ഷ പുരോഗതിയിലാണ്. സ്ഥിരീകരിക്കാൻ YES, റദ്ദാക്കാൻ NO, അല്ലെങ്കിൽ മാറ്റം പറയുക.",
        "आपका एक अनुरोध जारी है। पुष्टि के लिए YES, रद्द करने के लिए NO लिखें, या बदलाव बोलकर/लिखकर भेजें।",
    ),
    "handoff": (
        "Your message needs staff review. Please wait for the team before trying again.",
        "ജീവനക്കാർ നിങ്ങളുടെ സന്ദേശം പരിശോധിക്കണം. വീണ്ടും ശ്രമിക്കുന്നതിന് മുമ്പ് മറുപടിക്കായി കാത്തിരിക്കൂ.",
        "आपका संदेश कर्मचारी को देखना होगा। कृपया दोबारा कोशिश करने से पहले जवाब की प्रतीक्षा करें।",
    ),
}


def equipment_label(language: str, code: str) -> str:
    idx = ("en", "ml", "hi").index(language)
    return EQUIPMENT_LABELS[code][idx] if code in EQUIPMENT_LABELS else code


def unit_label(language: str, unit: str) -> str:
    idx = ("en", "ml", "hi").index(language)
    return UNIT_LABELS[unit][idx] if unit in UNIT_LABELS else unit


def render(language, key, **values):
    return MESSAGES[key][("en", "ml", "hi").index(language)].format(**values)
