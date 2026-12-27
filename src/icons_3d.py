"""Luxury 3D-Lit Metallic Burgundy, Champagne-Gold, Pearl-Ivory & Jewel-Toned SVG Icons + Official Google 'G'.

Every icon is hand-sculpted with multi-stop 3D Phong/metallic gradients, radial crystal glass domes,
beveled champagne-gold rims, internal 3D cast shadows, and specular highlights.
Supports both inline HTML (<svg>) for headings/cards and Base64 data URIs for crisp CSS tab icons —
infinitely sharp on Retina/4K displays with zero cartoon emojis and zero external network requests.
"""
import base64
import functools
import urllib.parse

# Official 4-color Google "G" Identity Logo SVG (exact Google brand colors)
GOOGLE_G_SVG = (
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 48 48' width='20' height='20'>"
    "<path fill='#EA4335' d='M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 "
    "14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z'/>"
    "<path fill='#4285F4' d='M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 "
    "5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z'/>"
    "<path fill='#FBBC05' d='M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19"
    "C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z'/>"
    "<path fill='#34A853' d='M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 "
    "2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z'/>"
    "</svg>"
)

GOOGLE_G_DATA_URI = "data:image/svg+xml," + urllib.parse.quote(GOOGLE_G_SVG)


def _orb_shell(uid: str, inner_svg: str, size_px: int = 48, shape: str = "squircle", for_css: bool = False) -> str:
    """Wrap sculpted 3D artwork inside a glossy studio-lit crystal burgundy glass orb with beveled gold rim."""
    rx = "32" if shape == "circle" else "17"
    inner_rx = str(int(rx) - 2)
    style_attr = (
        ""
        if for_css
        else " style='display:inline-block;flex-shrink:0;vertical-align:middle;"
        "filter:drop-shadow(0 6px 12px rgba(15,4,8,0.36));'"
    )
    return (
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64' width='{size_px}' height='{size_px}'{style_attr}>"
        f"<defs>"
        # Deep 3D radial burgundy crystal body with warm ambient bounce
        f"<radialGradient id='bg_{uid}' cx='32%' cy='22%' r='78%'>"
        f"<stop offset='0%' stop-color='#AD2C48'/>"
        f"<stop offset='46%' stop-color='#681226'/>"
        f"<stop offset='88%' stop-color='#2E0711'/>"
        f"<stop offset='100%' stop-color='#1F040B'/>"
        f"</radialGradient>"
        # Brushed Champagne-Gold 3D metallic gradient (multi-stop reflection)
        f"<linearGradient id='gold_{uid}' x1='12%' y1='6%' x2='88%' y2='94%'>"
        f"<stop offset='0%' stop-color='#FFF9E6'/>"
        f"<stop offset='26%' stop-color='#F6DA9C'/>"
        f"<stop offset='56%' stop-color='#D4A455'/>"
        f"<stop offset='82%' stop-color='#A47329'/>"
        f"<stop offset='100%' stop-color='#6E4914'/>"
        f"</linearGradient>"
        # Bright sunlit gold highlight gradient (for 3D top facets)
        f"<linearGradient id='goldhi_{uid}' x1='0%' y1='0%' x2='100%' y2='100%'>"
        f"<stop offset='0%' stop-color='#FFFDF2'/>"
        f"<stop offset='45%' stop-color='#F7DB9E'/>"
        f"<stop offset='100%' stop-color='#C89643'/>"
        f"</linearGradient>"
        # Pearl-ivory 3D ceramic / enamel gradient
        f"<linearGradient id='ivory_{uid}' x1='10%' y1='5%' x2='90%' y2='95%'>"
        f"<stop offset='0%' stop-color='#FFFFFF'/>"
        f"<stop offset='52%' stop-color='#F8EFF1'/>"
        f"<stop offset='85%' stop-color='#E4CFD6'/>"
        f"<stop offset='100%' stop-color='#C7AAB5'/>"
        f"</linearGradient>"
        # Jewel emerald 3D glass gradient (for positive checks / health)
        f"<linearGradient id='em_{uid}' x1='15%' y1='8%' x2='85%' y2='92%'>"
        f"<stop offset='0%' stop-color='#A7F3D0'/>"
        f"<stop offset='38%' stop-color='#34D399'/>"
        f"<stop offset='78%' stop-color='#059669'/>"
        f"<stop offset='100%' stop-color='#065F46'/>"
        f"</linearGradient>"
        # Jewel ruby 3D enamel gradient (for wax seals / locks / accents)
        f"<linearGradient id='ruby_{uid}' x1='15%' y1='8%' x2='85%' y2='92%'>"
        f"<stop offset='0%' stop-color='#FDA4AF'/>"
        f"<stop offset='40%' stop-color='#E11D48'/>"
        f"<stop offset='85%' stop-color='#9F1239'/>"
        f"<stop offset='100%' stop-color='#5A091E'/>"
        f"</linearGradient>"
        # Jewel sapphire glass lens gradient (for magnifying glass / lab flask / crystal glow)
        f"<linearGradient id='sky_{uid}' x1='15%' y1='10%' x2='85%' y2='90%'>"
        f"<stop offset='0%' stop-color='#E0F2FE'/>"
        f"<stop offset='45%' stop-color='#7DD3FC'/>"
        f"<stop offset='100%' stop-color='#0284C7'/>"
        f"</linearGradient>"
        # Top glossy glass specular dome reflection
        f"<linearGradient id='gloss_{uid}' x1='50%' y1='0%' x2='50%' y2='100%'>"
        f"<stop offset='0%' stop-color='#FFFFFF' stop-opacity='0.38'/>"
        f"<stop offset='52%' stop-color='#FFFFFF' stop-opacity='0.07'/>"
        f"<stop offset='100%' stop-color='#FFFFFF' stop-opacity='0'/>"
        f"</linearGradient>"
        # Bottom warm gold bounce light inside glass orb
        f"<radialGradient id='bounce_{uid}' cx='50%' cy='96%' r='48%'>"
        f"<stop offset='0%' stop-color='#F0CE8A' stop-opacity='0.28'/>"
        f"<stop offset='100%' stop-color='#F0CE8A' stop-opacity='0'/>"
        f"</radialGradient>"
        # Soft internal 3D cast shadow behind sculpted subject
        f"<filter id='sh_{uid}' x='-22%' y='-22%' width='144%' height='144%'>"
        f"<feDropShadow dx='0' dy='2.6' stdDeviation='1.9' flood-color='#120206' flood-opacity='0.68'/>"
        f"</filter>"
        f"</defs>"
        # Outer metallic gold bevel + deep burgundy crystal base
        f"<rect x='2' y='2' width='60' height='60' rx='{rx}' fill='url(#bg_{uid})' "
        f"stroke='url(#gold_{uid})' stroke-width='2.3'/>"
        # Bottom warm bounce glow
        f"<rect x='3.5' y='3.5' width='57' height='57' rx='{inner_rx}' fill='url(#bounce_{uid})'/>"
        # Subtle inner recessed rim for 3D glass thickness
        f"<rect x='5' y='5' width='54' height='54' rx='{inner_rx}' fill='none' "
        f"stroke='#FFFFFF' stroke-opacity='0.16' stroke-width='1.05'/>"
        # Specular glass dome highlight
        f"<path d='M10 6 H54 C57 6 58 10 58 18 C46 28 18 28 6 18 C6 10 7 6 10 6 Z' "
        f"fill='url(#gloss_{uid})'/>"
        # 3D-lit sculptural subject
        f"<g filter='url(#sh_{uid})'>{inner_svg}</g>"
        f"</svg>"
    )


def _build_artwork(name: str, uid: str) -> str:
    g = f"url(#gold_{uid})"
    gh = f"url(#goldhi_{uid})"
    iv = f"url(#ivory_{uid})"
    em = f"url(#em_{uid})"
    rb = f"url(#ruby_{uid})"
    sk = f"url(#sky_{uid})"

    artworks = {
        # 1. FYP Finder — 3D Sculpted Guiding Compass Rose + Faceted Star
        "finder": (
            f"<circle cx='32' cy='32' r='18' fill='#280710' fill-opacity='0.45' stroke='{g}' stroke-width='2.5'/>"
            f"<circle cx='32' cy='32' r='13.2' fill='none' stroke='{iv}' stroke-width='1' stroke-dasharray='2.5 2.5' opacity='0.6'/>"
            f"<polygon points='32,11.5 36.4,27.6 52.5,32 36.4,36.4 32,52.5 27.6,36.4 11.5,32 27.6,27.6' fill='{g}'/>"
            f"<polygon points='32,11.5 36.4,27.6 32,32' fill='#FFFCEB' opacity='0.85'/>"
            f"<polygon points='32,52.5 27.6,36.4 32,32' fill='#6B4512' opacity='0.6'/>"
            f"<circle cx='32' cy='32' r='4.4' fill='{iv}' stroke='#5A1021' stroke-width='1.4'/>"
            f"<circle cx='30.9' cy='30.9' r='1.3' fill='#FFFFFF'/>"
        ),
        # 2. Market & Idea Check — 3D Extruded Crystal Bars + Golden Growth Arrow
        "market": (
            f"<rect x='13.5' y='35' width='8' height='14' rx='2.4' fill='{iv}'/>"
            f"<rect x='13.5' y='35' width='3' height='14' rx='1.4' fill='#FFFFFF' opacity='0.5'/>"
            f"<rect x='25' y='28' width='8' height='21' rx='2.4' fill='{iv}'/>"
            f"<rect x='25' y='28' width='3' height='21' rx='1.4' fill='#FFFFFF' opacity='0.55'/>"
            f"<rect x='36.5' y='19.5' width='8.5' height='29.5' rx='2.4' fill='{g}'/>"
            f"<rect x='36.5' y='19.5' width='3.2' height='29.5' rx='1.4' fill='#FFF9E2' opacity='0.55'/>"
            f"<path d='M13 29 C21 26, 28 21, 47 13' fill='none' stroke='{gh}' stroke-width='3.4' stroke-linecap='round'/>"
            f"<polygon points='51.5,11 41.5,11.2 47,19.2' fill='#FFF7DD'/>"
            f"<rect x='11' y='48.5' width='42' height='2.2' rx='1.1' fill='#ECCB8B' opacity='0.8'/>"
        ),
        # 3. FYP Blueprint & Mentors — 3D Sculpted Golden Bridge Arch + Beacon Star
        "blueprint": (
            f"<path d='M11.5 45 Q32 20 52.5 45' fill='none' stroke='{g}' stroke-width='4.5' stroke-linecap='round'/>"
            f"<path d='M13.5 44 Q32 22.5 50.5 44' fill='none' stroke='#FFF7DC' stroke-width='1.1' opacity='0.65'/>"
            f"<rect x='10.5' y='44' width='43' height='4' rx='2' fill='{iv}'/>"
            f"<rect x='20.5' y='34' width='2.6' height='11' rx='1.3' fill='{g}'/>"
            f"<rect x='30.7' y='28.5' width='2.8' height='16.5' rx='1.4' fill='{g}'/>"
            f"<rect x='40.8' y='34' width='2.6' height='11' rx='1.3' fill='{g}'/>"
            f"<polygon points='32,9 34.6,15.9 41.5,18.5 34.6,21.1 32,28 29.4,21.1 22.5,18.5 29.4,15.9' fill='{gh}'/>"
            f"<circle cx='32' cy='18.5' r='2.3' fill='#FFFFFF'/>"
        ),
        # 4. Hardware Project — 3D Brushed-Gold Silicon Microchip Processor
        "Hardware": (
            f"<g fill='#ECCB8B'>"
            f"<rect x='22.8' y='10' width='2.4' height='8' rx='1.2'/><rect x='30.8' y='10' width='2.4' height='8' rx='1.2'/><rect x='38.8' y='10' width='2.4' height='8' rx='1.2'/>"
            f"<rect x='22.8' y='46' width='2.4' height='8' rx='1.2'/><rect x='30.8' y='46' width='2.4' height='8' rx='1.2'/><rect x='38.8' y='46' width='2.4' height='8' rx='1.2'/>"
            f"<rect x='10' y='22.8' width='8' height='2.4' rx='1.2'/><rect x='10' y='30.8' width='8' height='2.4' rx='1.2'/><rect x='10' y='38.8' width='8' height='2.4' rx='1.2'/>"
            f"<rect x='46' y='22.8' width='8' height='2.4' rx='1.2'/><rect x='46' y='30.8' width='8' height='2.4' rx='1.2'/><rect x='46' y='38.8' width='8' height='2.4' rx='1.2'/>"
            f"</g>"
            f"<rect x='17.5' y='17.5' width='29' height='29' rx='5.5' fill='{iv}' stroke='{g}' stroke-width='2.4'/>"
            f"<rect x='23.5' y='23.5' width='17' height='17' rx='3' fill='#5E1023' stroke='{g}' stroke-width='1.5'/>"
            f"<circle cx='32' cy='32' r='3.6' fill='{gh}'/>"
            f"<circle cx='31' cy='31' r='1.2' fill='#FFFFFF'/>"
        ),
        # 5. Software Project — 3D Frosted Glass Terminal + Gold Code Brackets
        "Software": (
            f"<rect x='11' y='14.5' width='42' height='35' rx='6.5' fill='#260710' fill-opacity='0.78' stroke='{g}' stroke-width='2.3'/>"
            f"<rect x='12.2' y='15.7' width='39.6' height='8.2' rx='4.5' fill='{iv}' fill-opacity='0.22'/>"
            f"<circle cx='17' cy='19.8' r='1.7' fill='#FB7185'/><circle cx='22.5' cy='19.8' r='1.7' fill='#FCD34D'/><circle cx='28' cy='19.8' r='1.7' fill='#34D399'/>"
            f"<polyline points='24,30.5 17.5,36.5 24,42.5' fill='none' stroke='{iv}' stroke-width='3.2' stroke-linecap='round' stroke-linejoin='round'/>"
            f"<polyline points='40,30.5 46.5,36.5 40,42.5' fill='none' stroke='{iv}' stroke-width='3.2' stroke-linecap='round' stroke-linejoin='round'/>"
            f"<path d='M35 28.5 L29 44.5' stroke='{gh}' stroke-width='3' stroke-linecap='round'/>"
        ),
        # 6. Combined Hardware + Software — 3D Dual Chip + Signal Node Bridge
        "Both": (
            f"<rect x='11' y='20' width='20' height='24' rx='4.5' fill='{iv}' stroke='{g}' stroke-width='2'/>"
            f"<rect x='16' y='26' width='10' height='12' rx='2' fill='#6E162A'/>"
            f"<rect x='31' y='30.6' width='8' height='2.8' rx='1.4' fill='#ECCB8B'/>"
            f"<path d='M37 32 L44.5 22.5 M37 32 L44.5 41.5' stroke='{gh}' stroke-width='2.6' stroke-linecap='round'/>"
            f"<circle cx='47.5' cy='21.5' r='5.4' fill='{g}'/><circle cx='46' cy='20' r='1.6' fill='#FFFFFF' opacity='0.8'/>"
            f"<circle cx='47.5' cy='42.5' r='5.4' fill='{iv}'/><circle cx='46' cy='41' r='1.6' fill='#FFFFFF'/>"
            f"<circle cx='37' cy='32' r='3.3' fill='#FFF7DE'/>"
        ),
        # 7. Career Alignment — 3D Sculpted Executive Briefcase
        "career": (
            f"<path d='M25 20 V16 C25 14.2 26.4 12.8 28.2 12.8 H35.8 C37.6 12.8 39 14.2 39 16 V20' "
            f"fill='none' stroke='{g}' stroke-width='3' stroke-linecap='round'/>"
            f"<rect x='12' y='20' width='40' height='29.5' rx='6.5' fill='{iv}' stroke='{g}' stroke-width='2.2'/>"
            f"<path d='M12 20 H52 V30 Q32 36.5 12 30 Z' fill='#FFFFFF' opacity='0.45'/>"
            f"<path d='M12 30.5 Q32 37 52 30.5' fill='none' stroke='#6E162A' stroke-width='2.2'/>"
            f"<rect x='28' y='29.5' width='8' height='6.5' rx='2' fill='{g}'/>"
            f"<rect x='30' y='31' width='4' height='1.6' rx='0.8' fill='#FFFCEB'/>"
        ),
        # 8. 4-Week Skill Roadmap — 3D Golden Winding Route + Location Pin
        "roadmap": (
            f"<path d='M15.5 48.5 C15.5 36.5, 48.5 38.5, 48.5 26 C48.5 18, 36.5 16.5, 32 16.5' fill='none' stroke='{g}' stroke-width='4' stroke-linecap='round'/>"
            f"<circle cx='15.5' cy='48.5' r='4.8' fill='{iv}' stroke='{g}' stroke-width='2'/>"
            f"<circle cx='35' cy='35.5' r='4.2' fill='{gh}'/>"
            f"<path d='M32 9.5 C27 9.5 23.2 13.3 23.2 18.2 C23.2 24.2 32 31 32 31 C32 31 40.8 24.2 40.8 18.2 C40.8 13.3 37 9.5 32 9.5 Z' fill='{rb}' stroke='{gh}' stroke-width='1.8'/>"
            f"<circle cx='32' cy='18' r='3.5' fill='#FFFFFF'/>"
        ),
        # 9. Job Hunt & CV Builder — 3D Precision Target Bullseye + Golden Dart
        "jobs": (
            f"<circle cx='31' cy='33' r='18.5' fill='{iv}' stroke='{g}' stroke-width='2.4'/>"
            f"<circle cx='31' cy='33' r='13' fill='{rb}'/>"
            f"<circle cx='31' cy='33' r='7.8' fill='{iv}'/>"
            f"<circle cx='31' cy='33' r='3.6' fill='{g}'/>"
            f"<path d='M31 33 L49.5 14.5' stroke='#FFF8E1' stroke-width='3' stroke-linecap='round'/>"
            f"<polygon points='52.5,11.5 43,13.5 49.5,20' fill='{gh}'/>"
        ),
        # 10. Market Trends — 3D Faceted Globe with Gold Meridians
        "trends": (
            f"<circle cx='32' cy='32' r='18.5' fill='{sk}' fill-opacity='0.26' stroke='{g}' stroke-width='2.5'/>"
            f"<ellipse cx='32' cy='32' rx='8.8' ry='18.5' fill='none' stroke='{iv}' stroke-width='1.8' opacity='0.9'/>"
            f"<rect x='13.5' y='31.1' width='37' height='1.8' rx='0.9' fill='#F7EBEE' opacity='0.85'/>"
            f"<rect x='16.5' y='22.2' width='31' height='1.5' rx='0.75' fill='#ECCB8B' opacity='0.8'/>"
            f"<rect x='16.5' y='40.3' width='31' height='1.5' rx='0.75' fill='#ECCB8B' opacity='0.8'/>"
            f"<circle cx='32' cy='32' r='4.2' fill='{gh}'/>"
            f"<circle cx='30.8' cy='30.8' r='1.3' fill='#FFFFFF'/>"
        ),
        # 11. Papers & Datasets — 3D Illuminated Open Book with Gold Spine
        "papers": (
            f"<path d='M32 20 C26 16 16.5 16 11.5 19.5 V46 C16.5 42.5 26 42.5 32 46.5 C38 42.5 47.5 42.5 52.5 46 V19.5 C47.5 16 38 16 32 20 Z' "
            f"fill='{iv}' stroke='{g}' stroke-width='2.2' stroke-linejoin='round'/>"
            f"<rect x='30.9' y='20' width='2.2' height='26.5' rx='1' fill='#6E162A'/>"
            f"<rect x='16.5' y='25.5' width='10.5' height='2' rx='1' fill='#7A1C2E'/>"
            f"<rect x='16.5' y='31' width='9.5' height='1.9' rx='0.95' fill='#7A1C2E' opacity='0.65'/>"
            f"<rect x='16.5' y='36.2' width='8' height='1.9' rx='0.95' fill='#7A1C2E' opacity='0.45'/>"
            f"<rect x='37' y='25.5' width='10.5' height='2' rx='1' fill='#7A1C2E'/>"
            f"<rect x='37' y='31' width='9.5' height='1.9' rx='0.95' fill='#7A1C2E' opacity='0.65'/>"
            f"<rect x='37' y='36.2' width='8' height='1.9' rx='0.95' fill='#7A1C2E' opacity='0.45'/>"
        ),
        # 12. About & Verification — 3D Faceted Emerald-Trimmed Shield + Check
        "about": (
            f"<path d='M32 11 L49.5 17.8 V31 C49.5 42 41.8 50 32 53.5 C22.2 50 14.5 42 14.5 31 V17.8 Z' "
            f"fill='{iv}' stroke='{g}' stroke-width='2.4' stroke-linejoin='round'/>"
            f"<path d='M32 12.5 L48 18.8 V31 C48 41 41 48.5 32 51.8 Z' fill='#E5D2D8' opacity='0.45'/>"
            f"<polyline points='23.8,32.5 29.6,38.4 41.2,26.2' fill='none' stroke='{em}' stroke-width='4.2' "
            f"stroke-linecap='round' stroke-linejoin='round'/>"
        ),
        # 13. Sign In with Email — 3D Pearl-Cream Sealed Envelope + Ruby Wax Seal
        "mail": (
            f"<rect x='11' y='18' width='42' height='29' rx='5.5' fill='{iv}' stroke='{g}' stroke-width='2.1'/>"
            f"<path d='M12.5 20.5 L32 35.5 L51.5 20.5' fill='#FFFFFF' opacity='0.65'/>"
            f"<path d='M12 20 L32 35 L52 20' fill='none' stroke='#8C4E5D' stroke-width='2' stroke-linejoin='round'/>"
            f"<path d='M12.5 45 L25 33.5 M51.5 45 L39 33.5' stroke='#C5A8B2' stroke-width='1.5' opacity='0.8'/>"
            f"<circle cx='32' cy='34.5' r='6.2' fill='{rb}' stroke='{gh}' stroke-width='1.8'/>"
            f"<circle cx='30.3' cy='32.8' r='1.8' fill='#FFFFFF' opacity='0.6'/>"
        ),
        # 14. Register with Email — 3D Sculpted Scholar Bust + Glowing Gold '+' Badge
        "register": (
            f"<circle cx='27.5' cy='23' r='8.5' fill='{iv}' stroke='{g}' stroke-width='1.8'/>"
            f"<circle cx='25' cy='20.5' r='2.4' fill='#FFFFFF' opacity='0.75'/>"
            f"<path d='M13.5 47.5 C13.5 38.5 19.5 34.5 27.5 34.5 C35.5 34.5 41.5 38.5 41.5 47.5 Z' "
            f"fill='{iv}' stroke='{g}' stroke-width='1.8' stroke-linejoin='round'/>"
            f"<circle cx='46' cy='41.5' r='9.5' fill='{em}' stroke='{gh}' stroke-width='2'/>"
            f"<rect x='44.5' y='36.3' width='3' height='10.4' rx='1.5' fill='#FFFFFF'/>"
            f"<rect x='40.8' y='40' width='10.4' height='3' rx='1.5' fill='#FFFFFF'/>"
        ),
        # 15. My Profile & Academic Hub — 3D Gold-Framed Executive Scholar Crest
        "profile": (
            f"<circle cx='32' cy='23.5' r='9' fill='{gh}' stroke='#FFF8E1' stroke-width='1.4'/>"
            f"<circle cx='29.5' cy='21' r='2.5' fill='#FFFFFF' opacity='0.65'/>"
            f"<path d='M15 49 C15 39 22 34.5 32 34.5 C42 34.5 49 39 49 49 Z' fill='{iv}' stroke='{g}' stroke-width='2' stroke-linejoin='round'/>"
            f"<polygon points='32,35.5 35.5,41.5 32,48.5 28.5,41.5' fill='{rb}'/>"
        ),
        # 16. Degree & Semester / Faculty Matching — 3D Sculpted Graduation Mortarboard + Gold Tassel
        "grad_cap": (
            f"<path d='M18.5 31 V41 C18.5 45 24.5 48 32 48 C39.5 48 45.5 45 45.5 41 V31 Z' fill='{iv}' stroke='{g}' stroke-width='1.8'/>"
            f"<polygon points='32,14.5 54,25.5 32,36.5 10,25.5' fill='{gh}' stroke='#FFF9E6' stroke-width='1.5' stroke-linejoin='round'/>"
            f"<polygon points='32,14.5 54,25.5 32,25.5' fill='#FFFFFF' opacity='0.32'/>"
            f"<path d='M48.5 28.2 V41.5' stroke='#FFF3C4' stroke-width='2.6' stroke-linecap='round'/>"
            f"<circle cx='48.5' cy='43.2' r='3.1' fill='{rb}' stroke='{gh}' stroke-width='1.3'/>"
            f"<circle cx='32' cy='25.5' r='2.5' fill='#5E1023'/>"
        ),
        # 17. My Skills — 3D Faceted Electric Champagne-Gold Lightning Bolt
        "skills": (
            f"<polygon points='36.5,10 17,34.5 30.5,34.5 27.5,54 47.5,28.5 33.8,28.5' "
            f"fill='{gh}' stroke='#FFFBE8' stroke-width='1.6' stroke-linejoin='round'/>"
            f"<polygon points='36.5,10 17,34.5 30.5,34.5 32,28.5' fill='#FFFFFF' opacity='0.38'/>"
            f"<polygon points='33.8,28.5 47.5,28.5 27.5,54' fill='#9E6A1C' opacity='0.34'/>"
        ),
        # 18. GPA & Degree Audit / Admin Overview — 3D Bar Chart + Emerald Seal
        "audit": (
            f"<rect x='12.5' y='35' width='8.5' height='15' rx='2.5' fill='{iv}'/>"
            f"<rect x='25' y='25' width='8.5' height='25' rx='2.5' fill='{gh}'/>"
            f"<rect x='37.5' y='15.5' width='8.5' height='34.5' rx='2.5' fill='{iv}'/>"
            f"<rect x='11' y='49.2' width='42' height='2.2' rx='1.1' fill='#ECCB8B'/>"
            f"<circle cx='45.5' cy='43.5' r='9' fill='{em}' stroke='#FFF8E1' stroke-width='1.8'/>"
            f"<polyline points='41.3,43.7 44.3,46.7 50,40.5' fill='none' stroke='#FFFFFF' stroke-width='2.6' stroke-linecap='round' stroke-linejoin='round'/>"
        ),
        # 19. Edit Courses & Grades / Build Manual — 3D Stacked Hardcover Textbooks + Gold Ribbon
        "courses": (
            f"<rect x='13' y='37' width='38' height='11.5' rx='3.2' fill='{iv}' stroke='{g}' stroke-width='1.8'/>"
            f"<rect x='16' y='25.5' width='35' height='11.5' rx='3.2' fill='{gh}' stroke='#FFF7DE' stroke-width='1.5'/>"
            f"<rect x='13' y='14' width='36' height='11.5' rx='3.2' fill='{rb}' stroke='{g}' stroke-width='1.8'/>"
            f"<rect x='18' y='17.8' width='18' height='2.4' rx='1.2' fill='#FFF7DE' opacity='0.9'/>"
            f"<rect x='20' y='29.8' width='16' height='2.2' rx='1.1' fill='#5E1023' opacity='0.7'/>"
            f"<polygon points='41,14 46.5,14 46.5,28 43.75,25.2 41,28' fill='#FFF6DB'/>"
        ),
        # 20. Projects & Saved / Blueprint Drafting Compass — 3D Brass Drafting Compass
        "projects": (
            f"<path d='M32 16 L18 50' stroke='{gh}' stroke-width='4.2' stroke-linecap='round'/>"
            f"<path d='M32 16 L46 50' stroke='{iv}' stroke-width='4.2' stroke-linecap='round'/>"
            f"<path d='M21 38 Q32 44 43 38' fill='none' stroke='{gh}' stroke-width='2.8' stroke-linecap='round'/>"
            f"<rect x='30.4' y='9.5' width='3.2' height='7' rx='1.6' fill='#FFF5D6'/>"
            f"<circle cx='32' cy='18.5' r='5.8' fill='{rb}' stroke='{gh}' stroke-width='2.2'/>"
            f"<circle cx='32' cy='18.5' r='2' fill='#FFFFFF'/>"
        ),
        # 21. Search All 360 FYPs — 3D Crystal Magnifying Glass with Sapphire Lens
        "search": (
            f"<path d='M39.5 39.5 L51.5 51.5' stroke='{gh}' stroke-width='6.2' stroke-linecap='round'/>"
            f"<path d='M39.5 39.5 L51.5 51.5' stroke='#FFF9E6' stroke-width='1.6' stroke-linecap='round' opacity='0.7'/>"
            f"<circle cx='28.5' cy='28.5' r='14.5' fill='{sk}' fill-opacity='0.34' stroke='{gh}' stroke-width='3.6'/>"
            f"<path d='M20.5 23.5 C22 19.5 26 17.5 30 18.2' fill='none' stroke='#FFFFFF' stroke-width='2.6' stroke-linecap='round' opacity='0.88'/>"
        ),
        # 22. FYP Discovery / Manage FYP Ideas — 3D Glowing Glass Filament Lightbulb
        "idea_bulb": (
            f"<path d='M32 11 C22.5 11 16.5 17.5 16.5 25.5 C16.5 31.2 20 35 23.5 38.5 C24.6 39.6 25 41 25 42.5 H39 "
            f"C39 41 39.4 39.6 40.5 38.5 C44 35 47.5 31.2 47.5 25.5 C47.5 17.5 41.5 11 32 11 Z' "
            f"fill='{gh}' stroke='#FFFCEB' stroke-width='1.8'/>"
            f"<ellipse cx='26.5' cy='21' rx='4.2' ry='6.5' fill='#FFFFFF' opacity='0.52' transform='rotate(-20 26.5 21)'/>"
            f"<rect x='25' y='43.5' width='14' height='4' rx='1.8' fill='{iv}'/>"
            f"<rect x='27' y='48.5' width='10' height='3.8' rx='1.9' fill='#C89643'/>"
        ),
        # 23. Validate Custom Idea / Idea Detail — 3D Cream Folio + Gold Fountain Pen
        "edit_doc": (
            f"<rect x='14' y='12.5' width='30' height='39' rx='4.5' fill='{iv}' stroke='{g}' stroke-width='2'/>"
            f"<rect x='19.5' y='20.5' width='18' height='2.5' rx='1.2' fill='#7A1C2E'/>"
            f"<rect x='19.5' y='27' width='15' height='2.2' rx='1.1' fill='#7A1C2E' opacity='0.6'/>"
            f"<rect x='19.5' y='33.2' width='12' height='2.2' rx='1.1' fill='#7A1C2E' opacity='0.45'/>"
            f"<path d='M33 43.5 L49.5 27 L54 31.5 L37.5 48 L31.5 49.5 Z' fill='{gh}' stroke='#5E1023' stroke-width='1.3' stroke-linejoin='round'/>"
            f"<path d='M47 29.5 L51.5 34' stroke='#7A1C2E' stroke-width='1.8'/>"
        ),
        # 24. Pick From Catalog (360 Ideas) — 3D Gold Archive Folder + Layered Files
        "folder": (
            f"<path d='M11.5 21 C11.5 18 13.8 16 16.5 16 H27 L31.5 21 H48.5 C51.2 21 53 23 53 25.5 V45.5 C53 48 51 50 48.5 50 H16 C13.5 50 11.5 48 11.5 45.5 Z' "
            f"fill='#C7933E' stroke='{gh}' stroke-width='1.8'/>"
            f"<rect x='16' y='22' width='32' height='10' rx='2.5' fill='{iv}'/>"
            f"<rect x='11.5' y='26.5' width='41.5' height='23.5' rx='4.5' fill='{gh}' stroke='#FFF8E1' stroke-width='1.5'/>"
            f"<rect x='25' y='35' width='14' height='3' rx='1.5' fill='#6E162A' opacity='0.65'/>"
        ),
        # 25. Eligible Next — 3D Glossy Emerald Orb + Raised Pearl Checkmark
        "check_ok": (
            f"<circle cx='32' cy='32' r='19' fill='{em}' stroke='#D1FAE5' stroke-width='2.2'/>"
            f"<ellipse cx='26' cy='21' rx='7' ry='4' fill='#FFFFFF' opacity='0.34' transform='rotate(-25 26 21)'/>"
            f"<polyline points='22.5,32.8 29,39.4 42.2,25' fill='none' stroke='#FFFFFF' stroke-width='4.5' stroke-linecap='round' stroke-linejoin='round'/>"
        ),
        # 26. Blocked — 3D Sculpted Ruby Padlock with Gold Shackle
        "blocked": (
            f"<path d='M22 28 V21 C22 15.5 26.5 11.5 32 11.5 C37.5 11.5 42 15.5 42 21 V28' "
            f"fill='none' stroke='{gh}' stroke-width='4.2' stroke-linecap='round'/>"
            f"<rect x='16' y='27' width='32' height='24' rx='6' fill='{rb}' stroke='{gh}' stroke-width='2.1'/>"
            f"<circle cx='32' cy='37' r='3.5' fill='#FFF7DE'/>"
            f"<rect x='30.6' y='39' width='2.8' height='6.5' rx='1.4' fill='#FFF7DE'/>"
        ),
        # 27. Bottlenecks — 3D Ornate Vintage Champagne-Gold Master Key
        "bottleneck": (
            f"<circle cx='22.5' cy='32' r='10.5' fill='none' stroke='{gh}' stroke-width='4.5'/>"
            f"<circle cx='22.5' cy='32' r='4.2' fill='#FFF7DE' opacity='0.45'/>"
            f"<rect x='31.5' y='29.6' width='21.5' height='4.8' rx='2.4' fill='{gh}'/>"
            f"<rect x='42.5' y='33.5' width='3.8' height='8' rx='1.5' fill='{gh}'/>"
            f"<rect x='48.5' y='33.5' width='3.8' height='6.2' rx='1.5' fill='{gh}'/>"
        ),
        # 28. Prerequisite Graph — 3D Connected Golden DAG Nodes
        "dag_graph": (
            f"<rect x='20' y='18.5' width='24' height='3' rx='1.5' fill='#F7DB9E'/>"
            f"<path d='M20 20 L32 44 M44 20 L32 44' stroke='{gh}' stroke-width='3' stroke-linecap='round'/>"
            f"<circle cx='20' cy='20' r='7.2' fill='{iv}' stroke='{g}' stroke-width='2.2'/>"
            f"<circle cx='44' cy='20' r='7.2' fill='{gh}' stroke='#FFF8E1' stroke-width='1.8'/>"
            f"<circle cx='32' cy='44.5' r='7.8' fill='{em}' stroke='#FFF8E1' stroke-width='1.8'/>"
        ),
        # 29. Saved Items — 3D Multi-Faceted Brushed Champagne-Gold 5-Point Star
        "star": (
            f"<polygon points='32,11 38.2,24 52.5,25.8 42,35.6 44.7,49.8 32,42.8 19.3,49.8 22,35.6 11.5,25.8 25.8,24' "
            f"fill='{gh}' stroke='#FFFCEB' stroke-width='1.7' stroke-linejoin='round'/>"
            f"<polygon points='32,11 38.2,24 32,32 25.8,24' fill='#FFFFFF' opacity='0.4'/>"
            f"<polygon points='32,32 42,35.6 44.7,49.8 32,42.8' fill='#9E6A1C' opacity='0.34'/>"
        ),
        # 30. Catalog Health — 3D Faceted Emerald Pulse Shield
        "health": (
            f"<path d='M32 11 L49.5 18 V31 C49.5 42 41.8 50 32 53.5 C22.2 50 14.5 42 14.5 31 V18 Z' "
            f"fill='{em}' stroke='{gh}' stroke-width='2.3' stroke-linejoin='round'/>"
            f"<polyline points='19,32 25.5,32 29,23 34,41 37.5,32 45,32' fill='none' stroke='#FFFFFF' stroke-width='3.2' stroke-linecap='round' stroke-linejoin='round'/>"
        ),
        # 31. 4-Week Focus Plan — 3D Desk Calendar
        "calendar": (
            f"<rect x='13' y='16.5' width='38' height='34.5' rx='5.5' fill='{iv}' stroke='{g}' stroke-width='2'/>"
            f"<path d='M13 22 C13 18.8 15.5 16.5 18.5 16.5 H45.5 C48.5 16.5 51 18.8 51 22 V27 H13 Z' fill='{rb}'/>"
            f"<rect x='21' y='11.5' width='4' height='9' rx='2' fill='{gh}'/>"
            f"<rect x='39' y='11.5' width='4' height='9' rx='2' fill='{gh}'/>"
            f"<rect x='19' y='32' width='6.5' height='5.5' rx='1.5' fill='#C7A4B0'/>"
            f"<rect x='28.8' y='32' width='6.5' height='5.5' rx='1.5' fill='{gh}'/>"
            f"<rect x='38.5' y='32' width='6.5' height='5.5' rx='1.5' fill='#C7A4B0'/>"
            f"<rect x='19' y='40.5' width='6.5' height='5.5' rx='1.5' fill='#C7A4B0'/>"
            f"<rect x='28.8' y='40.5' width='6.5' height='5.5' rx='1.5' fill='{em}'/>"
        ),
        # 32. Blind Human Evaluation — 3D Glass Lab Flask
        "science": (
            f"<rect x='25' y='12' width='14' height='3.5' rx='1.7' fill='{gh}'/>"
            f"<path d='M27.5 15.5 V26 L16.5 45.5 C15 48.2 17 51 20 51 H44 C47 51 49 48.2 47.5 45.5 L36.5 26 V15.5 Z' "
            f"fill='{iv}' fill-opacity='0.28' stroke='{iv}' stroke-width='2.2' stroke-linejoin='round'/>"
            f"<path d='M22.2 36.5 H41.8 L46.2 45.5 C47 47.3 45.8 49.2 43.8 49.2 H20.2 C18.2 49.2 17 47.3 17.8 45.5 Z' fill='{gh}'/>"
            f"<circle cx='28' cy='43' r='2.2' fill='#FFFFFF' opacity='0.75'/>"
            f"<circle cx='36' cy='40.5' r='1.7' fill='#FFFFFF' opacity='0.8'/>"
        ),
        # 33. MCS Archive / Overlap Check — 3D Classical Pillared University Archive
        "archive": (
            f"<polygon points='32,12 52,22.5 12,22.5' fill='{gh}' stroke='#FFF8E1' stroke-width='1.5' stroke-linejoin='round'/>"
            f"<rect x='14' y='22.5' width='36' height='3' rx='1' fill='{iv}'/>"
            f"<rect x='17' y='26' width='5' height='18' rx='1.5' fill='{iv}'/>"
            f"<rect x='29.5' y='26' width='5' height='18' rx='1.5' fill='{iv}'/>"
            f"<rect x='42' y='26' width='5' height='18' rx='1.5' fill='{iv}'/>"
            f"<rect x='11.5' y='44.5' width='41' height='5' rx='2' fill='{gh}'/>"
        ),
        # 34. CV Builder — 3D Executive Resume Folio
        "cv_doc": (
            f"<rect x='14.5' y='11.5' width='35' height='41' rx='5' fill='{iv}' stroke='{g}' stroke-width='2.1'/>"
            f"<circle cx='24.5' cy='22' r='4.5' fill='{rb}' stroke='{gh}' stroke-width='1.4'/>"
            f"<rect x='32' y='19' width='12' height='2.6' rx='1.3' fill='#7A1C2E'/>"
            f"<rect x='32' y='23.5' width='9' height='2' rx='1' fill='#7A1C2E' opacity='0.55'/>"
            f"<rect x='20' y='32' width='24' height='2.4' rx='1.2' fill='#7A1C2E' opacity='0.75'/>"
            f"<rect x='20' y='37.8' width='21' height='2.2' rx='1.1' fill='#7A1C2E' opacity='0.5'/>"
            f"<rect x='20' y='43.2' width='16' height='2.2' rx='1.1' fill='{em}'/>"
        ),
        # 35. Dataset Catalog — 3D Stacked Glossy Database Cylinders
        "dataset": (
            f"<path d='M16 20 V44 C16 48 23.2 51 32 51 C40.8 51 48 48 48 44 V20 Z' fill='{iv}' stroke='{g}' stroke-width='2'/>"
            f"<ellipse cx='32' cy='20' rx='16' ry='6.2' fill='{gh}' stroke='#FFF8E1' stroke-width='1.5'/>"
            f"<path d='M16 32 C16 35.8 23.2 38.5 32 38.5 C40.8 38.5 48 35.8 48 32' fill='none' stroke='#7A1C2E' stroke-width='2' opacity='0.75'/>"
            f"<path d='M16 42.5 C16 46 23.2 48.5 32 48.5 C40.8 48.5 48 46 48 42.5' fill='none' stroke='#7A1C2E' stroke-width='1.6' opacity='0.45'/>"
        ),
        # 36. Sync / Better Alternatives — 3D Twin Gold Orbital Refresh Arrows
        "sync": (
            f"<path d='M17 29 A15.5 15.5 0 0 1 44.5 21' fill='none' stroke='{gh}' stroke-width='4.2' stroke-linecap='round'/>"
            f"<polygon points='48.5,24.5 46,14.5 38,21.5' fill='#FFF6DA'/>"
            f"<path d='M47 35 A15.5 15.5 0 0 1 19.5 43' fill='none' stroke='{iv}' stroke-width='4.2' stroke-linecap='round'/>"
            f"<polygon points='15.5,39.5 18,49.5 26,42.5' fill='{iv}'/>"
        ),
        # 37. Idea Bridge Pro / Revenue — 3D Sculpted Royal Gold Crown with Ruby Gem
        "crown": (
            f"<polygon points='13,44 10,22 22.5,31 32,16 41.5,31 54,22 51,44' fill='{gh}' stroke='#FFFCEB' stroke-width='1.7' stroke-linejoin='round'/>"
            f"<rect x='13' y='44' width='38' height='6.5' rx='2.6' fill='{iv}' stroke='{g}' stroke-width='1.8'/>"
            f"<circle cx='32' cy='14.5' r='3.2' fill='#FFF7DE'/>"
            f"<circle cx='10.5' cy='20.5' r='2.5' fill='#FFF7DE'/>"
            f"<circle cx='53.5' cy='20.5' r='2.5' fill='#FFF7DE'/>"
            f"<polygon points='32,30 36,35.5 32,41 28,35.5' fill='{rb}' stroke='#FFF7DE' stroke-width='1.2'/>"
        ),
        # 38. Submission-Ready FYP Proposal & Viva Pack — 3D Document with Ribbon Seal
        "proposal": (
            f"<rect x='14' y='11' width='32' height='41' rx='5' fill='{iv}' stroke='{g}' stroke-width='2.1'/>"
            f"<rect x='19.5' y='19' width='21' height='2.8' rx='1.4' fill='#7A1C2E'/>"
            f"<rect x='19.5' y='25.5' width='18' height='2.2' rx='1.1' fill='#7A1C2E' opacity='0.65'/>"
            f"<rect x='19.5' y='31.5' width='14' height='2.2' rx='1.1' fill='#7A1C2E' opacity='0.45'/>"
            f"<circle cx='44.5' cy='41.5' r='9' fill='{gh}' stroke='#FFFCEB' stroke-width='1.8'/>"
            f"<polyline points='40.3,41.8 43.3,44.8 49,38.5' fill='none' stroke='#5E1023' stroke-width='2.8' stroke-linecap='round' stroke-linejoin='round'/>"
        ),
    }
    return artworks.get(name, artworks["finder"])


@functools.lru_cache(maxsize=256)
def icon_3d(name: str, size_px: int = 48, shape: str = "squircle") -> str:
    """Return a rich 3D-lit Burgundy + Champagne-Gold + Pearl-Ivory SVG medallion by semantic name."""
    uid = f"{name}_{size_px}_{shape}"
    return _orb_shell(uid, _build_artwork(name, uid), size_px=size_px, shape=shape, for_css=False)


@functools.lru_cache(maxsize=256)
def icon_3d_data_uri(name: str, size_px: int = 24, shape: str = "squircle") -> str:
    """Return a Base64 data URI of the 3D SVG icon for crisp CSS ::before rendering on tabs/buttons."""
    uid = f"css_{name}_{size_px}_{shape}"
    svg = _orb_shell(uid, _build_artwork(name, uid), size_px=size_px, shape=shape, for_css=True)
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def tab_bar_3d_css(tab_groups: dict, size_px: int = 24) -> str:
    """Build CSS injecting crisp 3D metallic icons onto every Streamlit st.tabs(..., key=...) tab button."""
    rules = [
        """
        div[data-baseweb="tab-list"] {
            gap: 0.45rem !important;
        }
        div[data-baseweb="tab-list"] button[role="tab"] {
            display: inline-flex !important;
            align-items: center !important;
            gap: 0.48rem !important;
            padding: 0.55rem 0.9rem !important;
            white-space: nowrap !important;
            border-radius: 12px 12px 0 0 !important;
            transition: background 0.18s ease, color 0.18s ease !important;
        }
        div[data-baseweb="tab-list"] button[role="tab"]:hover {
            background: rgba(122, 28, 46, 0.05) !important;
        }
        div[data-baseweb="tab-list"] button[role="tab"]::before {
            transition: transform 0.2s cubic-bezier(0.22, 1, 0.36, 1), filter 0.2s ease;
        }
        div[data-baseweb="tab-list"] button[role="tab"]:hover::before,
        div[data-baseweb="tab-list"] button[role="tab"][aria-selected="true"]::before {
            transform: translateY(-1px) scale(1.08);
            filter: drop-shadow(0 4px 8px rgba(110, 22, 42, 0.36));
        }
        """
    ]
    for group_key, icon_names in tab_groups.items():
        for idx, icon_name in enumerate(icon_names, start=1):
            uri = icon_3d_data_uri(icon_name, size_px=size_px)
            rules.append(
                f".st-key-{group_key} div[data-baseweb='tab-list'] button[role='tab']:nth-of-type({idx})::before {{\n"
                f"    content: '';\n"
                f"    display: inline-block;\n"
                f"    flex-shrink: 0;\n"
                f"    width: {size_px}px;\n"
                f"    height: {size_px}px;\n"
                f"    background-image: url(\"{uri}\");\n"
                f"    background-size: contain;\n"
                f"    background-repeat: no-repeat;\n"
                f"    background-position: center;\n"
                f"    filter: drop-shadow(0 2px 5px rgba(15, 4, 8, 0.24));\n"
                f"}}"
            )
    return "\n".join(rules)
