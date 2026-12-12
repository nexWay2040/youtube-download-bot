"""Game, genre, and format hashtag detection for monitored YouTube videos."""

import re
from typing import Optional

from ..utils import hashtag

_YT_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")

# Specific sequels and spin-offs MUST appear before base franchises so #GTA6 never matches #GTA5/#GTA
POPULAR_GAMES = [
    # ── GTA franchise (specific versions first!) ──
    (r"\b(gta\s*(?:6|vi)|grand\s*theft\s*auto\s*(?:6|vi)|гта\s*(?:6|vi))\b", "#GTA6"),
    (r"\b(gta\s*(?:5|v)|grand\s*theft\s*auto\s*(?:5|v)|гта\s*(?:5|v)|gta\s*rp|гта\s*рп|gta\s*online|гта\s*онлайн)\b", "#GTA5"),
    (r"\b(gta\s*(?:4|iv)|grand\s*theft\s*auto\s*(?:4|iv)|гта\s*(?:4|iv))\b", "#GTA4"),
    (r"\b(gta\s*san\s*andreas|san\s*andreas|гта\s*сан\s*андреас)\b", "#GTASanAndreas"),
    (r"\b(gta\s*vice\s*city|vice\s*city|вайс\s*сити)\b", "#GTAViceCity"),
    (r"\b(gta|гта|grand\s*theft\s*auto)\b", "#GTA"),

    # ── 2025–2026 Major AAA & Blockbuster Releases ──
    (r"\b(resident\s*evil\s*(?:requiem|9)|re\s*9|re9|обитель\s*зла\s*реквием|резидент\s*ивл\s*9)\b", "#ResidentEvilRequiem"),
    (r"\b(clair\s*obscur|expedition\s*33|экспедиция\s*33)\b", "#Expedition33"),
    (r"\b(kingdom\s*come[:\s]*deliverance\s*(?:2|ii)|kcd\s*2|кингдом\s*кам\s*2)\b", "#KingdomCome2"),
    (r"\b(monster\s*hunter\s*wilds|mhwilds|монстер\s*хантер\s*вайлдс)\b", "#MonsterHunterWilds"),
    (r"\b(split\s*fiction|сплит\s*фикшн)\b", "#SplitFiction"),
    (r"\b(hades\s*(?:2|ii)|хейдес\s*2)\b", "#Hades2"),
    (r"\b(hollow\s*knight[:\s]*silksong|silksong|силксонг)\b", "#Silksong"),
    (r"\b(death\s*stranding\s*(?:2|ii)|ds\s*2|дез\s*стрендинг\s*2)\b", "#DeathStranding2"),
    (r"\b(ghost\s*of\s*y[oō]tei|призрак\s*[её]т[еэ]й)\b", "#GhostOfYotei"),
    (r"\b(doom[:\s]*(?:the\s*)?dark\s*ages|дум[:\s]*(?:т[её]мные\s*века)?)\b", "#DoomTheDarkAges"),
    (r"\b(elden\s*ring[:\s]*nightreign|nightreign|элден\s*ринг\s*найтрейн|найтрейн)\b", "#EldenRingNightreign"),
    (r"\b(mafia[:\s]*(?:the\s*)?old\s*country|mafia\s*4|мафия[:\s]*(?:старая\s*страна|4))\b", "#MafiaTheOldCountry"),
    (r"\b(silent\s*hill\s*f|сайлент\s*хилл\s*f)\b", "#SilentHillf"),
    (r"\b(silent\s*hill[:\s]*townfall)\b", "#SilentHillTownfall"),
    (r"\b(dying\s*light[:\s]*(?:the\s*)?beast|даинг\s*лайт[:\s]*зверь)\b", "#DyingLightTheBeast"),
    (r"\b(battlefield\s*6|bf\s*6|батлфилд\s*6)\b", "#Battlefield6"),
    (r"\b(arc\s*raiders|арк\s*рейдерс)\b", "#ARCRaiders"),
    (r"\b(assassin'?s\s*creed[:\s]*shadows|ac\s*shadows|ассасин\s*(?:крид\s*)?тени)\b", "#AssassinsCreedShadows"),
    (r"\b(civilization\s*(?:7|vii)|civ\s*7|цивилизация\s*7)\b", "#Civilization7"),
    (r"\b(metal\s*gear\s*solid\s*(?:delta|Δ)|mgs\s*delta|snake\s*eater)\b", "#MGSDelta"),
    (r"\b(donkey\s*kong\s*bananza|донки\s*конг\s*бананза)\b", "#DonkeyKongBananza"),
    (r"\b(mario\s*kart\s*world)\b", "#MarioKartWorld"),
    (r"\b(blue\s*prince)\b", "#BluePrince"),
    (r"\b(dispatch\s*(?:game|игра))\b", "#Dispatch"),
    (r"\b(oblivion\s*remastered|ремастер\s*обливиона)\b", "#OblivionRemastered"),
    (r"\b(little\s*nightmares\s*(?:3|iii)|маленькие\s*кошмары\s*3|литл\s*найтмэрс\s*3)\b", "#LittleNightmares3"),
    (r"\b(forza\s*horizon\s*6|fh\s*6|форза\s*хорайзон\s*6)\b", "#ForzaHorizon6"),
    (r"\b(crimson\s*desert|багряная\s*пустыня)\b", "#CrimsonDesert"),
    (r"\b(slay\s*the\s*spire\s*(?:2|ii)|sts\s*2)\b", "#SlayTheSpire2"),
    (r"\b(mina\s*the\s*hollower)\b", "#MinaTheHollower"),
    (r"\b(reanimal|реанимал)\b", "#REANIMAL"),
    (r"\b(pathologic\s*(?:3|iii)|мор\s*3)\b", "#Pathologic3"),
    (r"\b(nioh\s*(?:3|iii))\b", "#Nioh3"),
    (r"\b(pragmata)\b", "#Pragmata"),
    (r"\b(007[:\s]*first\s*light)\b", "#007FirstLight"),
    (r"\b(marvel'?s\s*wolverine|росомаха\s*игра)\b", "#Wolverine"),
    (r"\b(control\s*resonant)\b", "#ControlResonant"),
    (r"\b(onimusha[:\s]*way\s*of\s*the\s*sword|onimusha)\b", "#Onimusha"),
    (r"\b(phantom\s*blade\s*zero)\b", "#PhantomBladeZero"),
    (r"\b(gears\s*of\s*war[:\s]*e-?day)\b", "#GearsOfWarEDay"),
    (r"\b(subnautica\s*2|сабнатика\s*2)\b", "#Subnautica2"),
    (r"\b(s\.?t\.?a\.?l\.?k\.?e\.?r\.?\s*2|сталкер\s*2)\b", "#STALKER2"),
    (r"\b((?:the\s*)?witcher\s*(?:4|iv)|ведьмак\s*4)\b", "#Witcher4"),
    (r"\b((?:the\s*)?outer\s*worlds\s*2)\b", "#TheOuterWorlds2"),
    (r"\b(avowed)\b", "#Avowed"),
    (r"\b(ninja\s*gaiden\s*4)\b", "#NinjaGaiden4"),
    (r"\b(bloodlines\s*2)\b", "#Bloodlines2"),

    # ── 2025–2026 Viral Indie, Co-op & Horror Hits ──
    (r"\b(r\.?e\.?p\.?o\.?|репо)\b", "#REPO"),
    (r"\b(schedule\s*(?:1|i)|шедул\s*1)\b", "#ScheduleI"),
    (r"\b(no,?\s*i'?m\s*not\s*a\s*human|нет,?\s*я\s*не\s*человек)\b", "#NoImNotAHuman"),
    (r"\b(quarantine\s*zone[:\s]*(?:the\s*last\s*check)?|карантинная\s*зона)\b", "#QuarantineZone"),
    (r"\b(rv\s*there\s*yet)\b", "#RVThereYet"),
    (r"\b(kletka|клетка\s*(?:игра|хоррор|game)|(?:игра|хоррор)\s*клетка)\b", "#KLETKA"),
    (r"\b(mage\s*arena)\b", "#MageArena"),
    (r"\b(miside|мисайд)\b", "#MiSide"),
    (r"\b(escape\s*the\s*backrooms|побег\s*из\s*закулисья)\b", "#EscapeTheBackrooms"),
    (r"\b(big\s*walk)\b", "#BigWalk"),
    (r"\b(meccha\s*chameleon)\b", "#MecchaChameleon"),
    (r"\b(clover\s*pit|cloverpit)\b", "#CloverPit"),
    (r"\b(лихо\s*одноглазое|one[- ]eyed\s*likho)\b", "#ЛихоОдноглазое"),

    # ── Evergreen Popular Games & Base Franchises ──
    (r"\b(minecraft|майнкрафт|майн)\b", "#Minecraft"),
    (r"\b(roblox|роблокс)\b", "#Roblox"),
    (r"\b(brawl\s*stars|бравл\s*старс|бравл)\b", "#BrawlStars"),
    (r"\b(standoff\s*2|стандофф\s*2|стандофф|стандик)\b", "#Standoff2"),
    (r"\b(counter[- ]*strike\s*2|cs\s*2|кс\s*2|csgo|cs:go|ксго)\b", "#CS2"),
    (r"\b(dota\s*2|дота\s*2|дота|дотка)\b", "#Dota2"),
    (r"\b(genshin\s*impact|геншин\s*импакт|геншин)\b", "#GenshinImpact"),
    (r"\b(honkai[:\s]*star\s*rail|хонкай)\b", "#HonkaiStarRail"),
    (r"\b(fnaf|фнаф|five\s*nights\s*at\s*freddy)\b", "#FNAF"),
    (r"\b(pubg|пабг|пубг)\b", "#PUBG"),
    (r"\b(fortnite|фортнайт)\b", "#Fortnite"),
    (r"\b(rust|раст)\b", "#Rust"),
    (r"\b(lethal\s*company|летал\s*компани)\b", "#LethalCompany"),
    (r"\b(phasmophobia|фазмофобия|фазма)\b", "#Phasmophobia"),
    (r"\b(poppy\s*playtime|поппи\s*плейтайм)\b", "#PoppyPlaytime"),
    (r"\b(among\s*us|амонг\s*ас|амонгас)\b", "#AmongUs"),
    (r"\b(geometry\s*dash|геометрия\s*даш|гд)\b", "#GeometryDash"),
    (r"\b(terraria|террария)\b", "#Terraria"),
    (r"\b(sims\s*4|симс\s*4)\b", "#Sims4"),
    (r"\b(the\s*sims|симс)\b", "#TheSims"),
    (r"\b(valorant|валорант)\b", "#Valorant"),
    (r"\b(apex\s*legends|апекс)\b", "#ApexLegends"),
    (r"\b(world\s*of\s*tanks|мир\s*танков|танки|wot)\b", "#МирТанков"),
    (r"\b(tanks\s*blitz|blitz|блиц)\b", "#TanksBlitz"),
    (r"\b(elden\s*ring|элден\s*ринг)\b", "#EldenRing"),
    (r"\b(cyberpunk|киберпанк)\b", "#Cyberpunk2077"),
    (r"\b(witcher|ведьмак)\b", "#Ведьмак3"),
    (r"\b(stalker|сталкер)\b", "#Сталкер"),
    (r"\b(subnautica|сабнатика)\b", "#Subnautica"),
    (r"\b(dying\s*light|даинг\s*лайт)\b", "#DyingLight"),
    (r"\b(fall\s*guys|фол\s*гайз)\b", "#FallGuys"),
    (r"\b(cuphead|капхед)\b", "#Cuphead"),
    (r"\b(undertale|андертейл)\b", "#Undertale"),
    (r"\b(detroit[:\s]*become\s*human|детройт)\b", "#Detroit"),
    (r"\b(clash\s*royale|клеш\s*рояль|клеш)\b", "#ClashRoyale"),
    (r"\b(euro\s*truck|етс\s*2|ets\s*2)\b", "#ETS2"),
    (r"\b(beamng|бимка)\b", "#BeamNG"),
    (r"\b(garry\'?s\s*mod|гаррис\s*мод|гмод|gmod)\b", "#GarrysMod"),
    (r"\b(dead\s*by\s*daylight|дбд|dbd)\b", "#DBD"),
    (r"\b(atomic\s*heart|атомик\s*харт)\b", "#AtomicHeart"),
    (r"\b(assassin\'?s\s*creed|ассасин)\b", "#AssassinsCreed"),
    (r"\b(tenebris\s*somnia|тенебрис\s*сомния)\b", "#TenebrisSomnia"),
    (r"\b(the\s*walten\s*files|волтен\s*файлс|файлы\s*волтена)\b", "#TheWaltenFiles"),
    (r"\b(mandela\s*catalogue|каталог\s*манделы)\b", "#MandelaCatalogue"),
    (r"\b(bendy\s*and\s*the\s*ink\s*machine|бенди)\b", "#Bendy"),
    (r"\b(hello\s*neighbor|привет\s*сосед)\b", "#HelloNeighbor"),
    (r"\b(baldi\'?s\s*basics|балди)\b", "#BaldisBasics"),
    (r"\b(granny|бабка\s*гренни|гренни)\b", "#Granny"),
    (r"\bdoors\b(?!\s*(?:closed|open|way))", "#DOORS"),
    (r"\b(silent\s*hill|сайлент\s*хилл)\b", "#SilentHill"),
    (r"\b(resident\s*evil|резидент\s*ивл|биохазард)\b", "#ResidentEvil"),
    (r"\b(outlast|аутласт)\b", "#Outlast"),
    (r"\b(amnesia|амнезия)\b", "#Amnesia"),
    (r"\bscp\b", "#SCP"),
    (r"\b(backrooms|бэкрумс|закулисье)\b", "#Backrooms"),
    (r"\b(little\s*nightmares|литл\s*найтмэрс)\b", "#LittleNightmares"),
    (r"\b(content\s*warning)\b", "#ContentWarning"),
    (r"\b(choo[- ]*choo\s*charles|чух[- ]*чух\s*чарльз)\b", "#ChooChooCharles"),
    (r"\b(buckshot\s*roulette)\b", "#BuckshotRoulette"),
    (r"\b(inscryption)\b", "#Inscryption"),
    (r"\b(piggy)\b", "#Piggy"),
    (r"\b(dayz|дэй\s*зэт)\b", "#DayZ"),
    (r"\b(analog\s*horror|аналоговый\s*хоррор)\b", "#АналоговыйХоррор"),
    (r"\b(fears\s*to\s*fathom)\b", "#FearsToFathom"),
]

IGNORE_IN_PARENTHESES = {
    "18+", "финал", "конец", "часть", "серия", "сезон", "обзор", "стрим",
    "нарезка", "shorts", "reupload", "4k", "60fps", "hd", "full hd",
    "шок", "жесть", "эксперимент", "voice", "дубляж", "реакция", "react",
}


def format_clean_hashtag(text: str) -> str:
    clean = re.sub(r"[^\w\s]", "", text or "").strip()
    words = clean.split()
    return ("#" + "".join(w.capitalize() for w in words)) if words else ""


def _match_popular_game(candidate: str) -> Optional[str]:
    for pattern, gtag in POPULAR_GAMES:
        if re.search(pattern, candidate, re.IGNORECASE):
            return gtag
    return None


def extract_game_from_title_patterns(title: str) -> Optional[str]:
    m_arrow = re.search(r"[►▶]\s*(?:\[[^\]]+\]\s*)?([A-Za-zА-Яа-я0-9\s:\'\-–]+)", title)
    if m_arrow:
        candidate = m_arrow.group(1).strip()
        cleaned = re.sub(
            r"(\s*#\d+|\s+часть\s*\d*|\s+финал|\s+серия\s*\d*|\s+конец).*$",
            "",
            candidate,
            flags=re.IGNORECASE,
        ).strip()
        if len(cleaned) >= 2 and not cleaned.isdigit():
            return _match_popular_game(cleaned) or format_clean_hashtag(cleaned)

    for match in re.finditer(r"[\(\[]\s*([A-Za-z0-9\s:\'\-\?!\.]{2,35})\s*[\)\]]", title):
        cand = match.group(1).strip()
        if any(ign in cand.lower() for ign in IGNORE_IN_PARENTHESES):
            continue
        cleaned = re.sub(r"[\?!]+$", "", cand).strip()
        if len(cleaned) >= 2 and not cleaned.isdigit():
            return _match_popular_game(cleaned) or format_clean_hashtag(cleaned)

    return None


def detect_video_tags(meta: dict, title: str) -> list:
    desc = (meta.get("description") or "").strip()
    text = f"{title} {desc}".lower()
    tags = [str(t).lower() for t in (meta.get("tags") or [])]
    found_tags = []

    is_irl = bool(re.search(r"\b(в реальной жизни|в реале|в реальности|на самом деле|вживую|irl|live action)\b", text))

    if re.search(r"\b(обзор|мнение|распаковка|тест|review|разбор игры|первый взгляд|стоит ли)\b", title, re.IGNORECASE):
        found_tags.append("🔍 #Обзор")
    elif re.search(r"\b(теория|теории|сюжет|лор|вся правда|секреты|пасхалки|айсберг|история создания|концовка|объяснение)\b", title, re.IGNORECASE):
        found_tags.append("🧠 #Теории")
    elif re.search(r"\b(реакция|смотрит|реагирует|реакция на|react)\b", title, re.IGNORECASE):
        found_tags.append("👀 #Реакция")
    elif re.search(r"\b(челлендж|24 часа|100 дней|кто последний|эксперимент|challenge|я выжил|я провел|попробуй не)\b", title, re.IGNORECASE):
        found_tags.append("🏆 #Челлендж")
    elif is_irl:
        found_tags.append("⛺ #ВРеале")

    if re.search(r"\b(инди хоррор|страшная игра|horror|herror|жуткая игра|хоррор игра|пугалка)\b", title, re.IGNORECASE):
        if "🔍 #Обзор" not in found_tags:
            found_tags.append("👻 #Хоррор")

    game_tag = extract_game_from_title_patterns(title) or _match_popular_game(title)
    if not game_tag:
        raw_game = meta.get("game")
        if raw_game and isinstance(raw_game, str) and len(raw_game.strip()) > 1:
            game_tag = _match_popular_game(raw_game) or format_clean_hashtag(raw_game)
    if not game_tag:
        m_game = re.search(r"(?:игра|game)[:\s]+([^\n\r,]+)", desc, re.IGNORECASE)
        if m_game:
            found_name = m_game.group(1).strip()
            game_tag = _match_popular_game(found_name)
            if not game_tag and len(found_name) < 25:
                game_tag = format_clean_hashtag(found_name)
    if not game_tag:
        for t in tags:
            game_tag = _match_popular_game(t)
            if game_tag:
                break

    if game_tag:
        found_tags.append(f"🎮 {game_tag}")
    return found_tags


def build_video_caption(
    title: str,
    uploader: str,
    video_id: str,
    tags_list: Optional[list] = None,
    translated_title: Optional[str] = None,
    caption_suffix: str = "",
    author_tag: Optional[str] = None,
    is_youtube: bool = True,
    source_url: Optional[str] = None,
    max_length: int = 1024,
) -> str:
    """Build a unified, monitor-compatible Telegram media caption with hashtags and source link."""
    if author_tag:
        resolved_author = author_tag if author_tag.startswith("#") else f"#{author_tag.lstrip('#')}"
    else:
        resolved_author = hashtag(uploader)

    footer_lines = []
    if tags_list:
        footer_lines.append(" ".join(str(x) for x in tags_list if x))
    footer_lines.append(f"👤 {resolved_author}")

    vid_str = str(video_id or "").strip()
    if is_youtube and _YT_VIDEO_ID_RE.fullmatch(vid_str):
        footer_lines.append(f"🔗 youtu.be/{vid_str}")
    elif source_url:
        footer_lines.append(f"🔗 {source_url}")

    footer = "\n".join(footer_lines)

    title_text = (title or f"Video {vid_str}").strip()
    ru_text = (translated_title or "").strip()
    if ru_text == title_text:
        ru_text = ""

    def _assemble(t_val: str, r_val: str) -> str:
        header = f"🎬 **{t_val}**{caption_suffix}"
        if r_val:
            header += f"\n🇷🇺 *{r_val}*"
        return f"{header}\n\n{footer}"

    caption = _assemble(title_text, ru_text)
    if len(caption) <= max_length:
        return caption

    # Preserve footer intact; trim translated_title first if needed, then title_text
    if ru_text:
        overhead = len(_assemble(title_text, "")) + len("\n🇷🇺 **")
        avail_ru = max_length - overhead
        if avail_ru < 12:
            ru_text = ""
        else:
            ru_text = ru_text[: max(1, avail_ru - 1)].rstrip() + "…"

    caption = _assemble(title_text, ru_text)
    if len(caption) > max_length:
        overhead = len(_assemble("", ru_text))
        avail_title = max(10, max_length - overhead - 1)
        title_text = title_text[:avail_title].rstrip() + "…"
        caption = _assemble(title_text, ru_text)

    return caption[:max_length] if len(caption) > max_length else caption
