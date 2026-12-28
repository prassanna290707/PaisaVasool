"""The fixed topic list for Trend Scout.

Chosen from training posts only (before 9 January 2026) and by general knowledge. Do not change it after the
final test starts. A post belongs to a topic if its title, or a hashtag in its title or description, has one of the
words. A * means "any word starting with this". Filler tags such as #viral and #fyp are left out on purpose.
"""
import re

TOPICS = {
    # tech
    "iphone": "iphone*", "apple": "apple ios macos airpods*", "samsung": "samsung*", "galaxy phones": "galaxy* galaxys* s25* s26*",
    "foldable phones": "fold flip foldable fold7 zfold* zflip*", "oneplus": "oneplus*", "xiaomi and redmi": "xiaomi* redmi*",
    "poco": "poco*", "vivo and iqoo": "vivo* iqoo*", "oppo": "oppo*", "realme": "realme*", "motorola": "motorola* moto",
    "google pixel": "pixel* googlepixel*", "nothing phone": "nothingphone* cmf", "smartphones": "smartphone* phone phones mobile mobiles",
    "phone cameras": "camera cameras photography zoom", "phone battery and charging": "battery charging charger powerbank",
    "android tips": "android androidtips", "ipad and tablets": "ipad* tablet*", "macbook and laptops": "macbook* laptop*",
    "windows and pc tips": "windows windows11 excel msword computer", "pc building": "pcbuild* pcgaming gpu rtx* nvidia amd ryzen* pcsetup custompc",
    "keyboards and mice": "keyboard* mouse", "headphones and earbuds": "headphone* headset* earbuds* airpods* earphone*",
    "smartwatch": "smartwatch* applewatch", "gadgets": "gadget* techgadgets", "unboxing": "unboxing*", "ai tools": "chatgpt ai openai aitools claude grok",
    "google gemini": "gemini* nanobanana", "robots": "robot* humanoid", "drones": "drone* fpv", "whatsapp and instagram tips": "whatsapp* instagram",
    "phone repair": "repair* restoration", "online scams": "scam* hacker hacked", "shopping deals": "flipkart amazon sale deals bigbilliondays blackfriday",
    # games
    "fortnite": "fortnite*", "minecraft": "minecraft*", "roblox": "roblox* brainrot stealabrainrot growagarden", "gta": "gta* gtav gtaonline",
    "free fire": "freefire* garena", "bgmi and pubg": "bgmi* pubg*", "playstation": "ps5* playstation* ps4", "nintendo": "nintendo* switch2 mario pokemon*",
    "xbox": "xbox*", "call of duty": "callofduty* cod warzone blackops*", "valorant and cs": "valorant* cs2 csgo", "horror games": "horror horrorgaming fnaf",
    "gaming setup": "setup gamingsetup desksetup", "esports": "esports* tournament", "retro games": "retro retrogaming nostalgia",
    "marvel": "marvel* spiderman avengers", "anime": "anime* naruto onepiece demonslayer",
    # comedy, people, trends
    "pranks": "prank*", "challenges": "challenge*", "relatable comedy": "relatable* pov", "couples": "couple* relationship* husband wife girlfriend boyfriend",
    "parents and family": "mom dad mother father parents parenting family", "siblings": "sister* brother* sibling*", "school life": "school* teacher* student* classroom",
    "exams and study": "exam* study upsc jee neet ssc", "memes": "meme*", "magic": "magic* illusion", "dance": "dance* dancing",
    "mrbeast and big youtubers": "mrbeast* ishowspeed speed kaicenat", "celebrities": "celebrity* trump taylorswift", "movies and tv": "movie* netflix film cinema squidgame*",
    "disney": "disney*", "music and songs": "music song songs singing singer", "ranking videos": "ranking* rank tierlist", "motivation": "motivation* success mindset",
    "money and business": "money business millionaire rich finance", "asmr": "asmr* satisfying*",
    # beauty and lifestyle
    "makeup": "makeup* lipstick* foundation mascara eyeliner blush", "skincare": "skincare* sunscreen* acne serum", "hair": "hair* hairstyle* haircare",
    "nails": "nail nails nailart*", "perfume": "perfume* fragrance*", "fashion": "fashion* outfit* style ootd", "get ready with me": "grwm*",
    "shopping hauls": "haul* shopping", "wedding": "wedding* bride bridal marriage", "baby and pregnancy": "baby babies pregnancy pregnant newborn",
    "cleaning": "cleaning* cleaninghacks", "home and garden": "garden* kitchen homedecor", "travel": "travel* trip vacation airport flight",
    "vlogs": "vlog* minivlog* dayinmylife", "life hacks": "hack hacks lifehack* tricks",
    # food
    "recipes": "recipe* cooking homemade", "burgers and pizza": "burger* pizza* fastfood mcdonalds", "street food": "streetfood* foodie*",
    "desserts": "dessert* cake* icecream cookies baking", "chocolate and candy": "chocolate* candy*", "chicken and meat": "chicken steak beef meat bbq",
    "healthy food": "healthy* protein* diet nutrition", "drinks": "drink drinks coffee juice tea",
    # health, sport
    "gym and workouts": "gym* workout* fitness* exercise* bodybuilding", "weight loss": "weightloss fatloss calisthenics", "health tips": "health* doctor* medicine medical",
    "teeth": "teeth dentist* dental", "football": "football* soccer* messi ronaldo worldcup* fifa*", "basketball": "basketball* nba", "cricket": "cricket* ipl* viratkohli",
    "american football": "nfl* superbowl", "golf": "golf*", "boxing and ufc": "ufc boxing mma wwe", "olympics and winter sport": "olympics* ski skiing snowboard* skating",
    "parkour and stunts": "parkour* stunt* gymnastics*",
    # science, making, animals, vehicles
    "space": "space* nasa earth moon planet* universe", "science experiments": "science* experiment* physics chemistry", "history": "history*",
    "geography and countries": "countries country flag* geography map", "facts": "fact facts didyouknow", "maths": "math maths mathematics mathtricks",
    "engineering": "engineering* dcmotor electronics electrical", "diy and crafts": "diy* craft* handmade", "drawing": "drawing* sketch* draw", "painting": "painting* paint",
    "animation": "animation* cartoon* animated", "3d printing": "3dprinting 3dprint* 3dprinted", "lego and toys": "lego* toy toys", "slime and clay": "slime* clay*",
    "dogs": "dog dogs puppy", "cats": "cat cats kitten", "wild animals": "animals animal wildlife shark* lion snake", "cars": "car cars supercar* automobile*",
    "electric cars and tesla": "tesla* ev cybertruck", "bikes and trucks": "bike* motorcycle* truck* tractor*", "police": "police cops cop", "army and war": "army military war soldier",
    "law and rights": "law lawyer legal",
    # seasons
    "christmas": "christmas* santa xmas", "halloween": "halloween*", "new year": "newyear* newyears", "valentines": "valentine* valentines*", "easter": "easter*",
    "ramadan and eid": "ramadan* ramzan eid*", "indian festivals": "diwali* holi navratri rakhi ganpati", "summer": "summer* beach pool", "winter and snow": "winter* snow*",
    "birthdays and gifts": "birthday* gift gifts",
}
_exact, _prefix = {}, []
for _t, _w in TOPICS.items():
    for _x in _w.split():
        if _x.endswith("*"):
            _prefix.append((_x[:-1], _t))
        else:
            _exact.setdefault(_x, set()).add(_t)
_seen = {}


def _word_topics(w):
    if w not in _seen:
        _seen[w] = frozenset(_exact.get(w, set()) | {t for p, t in _prefix if w.startswith(p)})
    return _seen[w]


def topics_of(title, description=""):
    title = str(title).lower()
    words = re.findall(r"\w+", title) + re.findall(r"#(\w+)", str(description).lower())
    return set().union(*(_word_topics(w) for w in words)) if words else set()
