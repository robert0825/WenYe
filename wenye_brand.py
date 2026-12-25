"""Print and desktop artwork for the WenYe folded-page mark, in 1280-unit coordinates."""

MARK = """<defs>
  <linearGradient id="left" x1="0" y1="0" x2="0.98" y2="0.84">
    <stop offset="0" stop-color="#1639CD"/>
    <stop offset="0.72" stop-color="#0827B5"/>
    <stop offset="1" stop-color="#04167F"/>
  </linearGradient>
  <linearGradient id="right" x1="0" y1="0.82" x2="0.8" y2="0.26">
    <stop offset="0" stop-color="#082CB1"/>
    <stop offset="0.52" stop-color="#054BE9"/>
    <stop offset="1" stop-color="#0964FC"/>
  </linearGradient>
  <linearGradient id="turn" x1="0.5" y1="0.22" x2="0.5" y2="0.45">
    <stop offset="0" stop-color="#002B9C" stop-opacity="0.66"/>
    <stop offset="1" stop-color="#0639C2" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="front" x1="0.5" y1="0" x2="0.5" y2="1">
    <stop offset="0" stop-color="#2278FF"/>
    <stop offset="0.5" stop-color="#0C5EFF"/>
    <stop offset="1" stop-color="#0044E7"/>
  </linearGradient>
  <linearGradient id="corner" x1="0" y1="1" x2="0.68" y2="0.32">
    <stop offset="0" stop-color="#179BFF"/>
    <stop offset="1" stop-color="#45C9FF"/>
  </linearGradient>
</defs>
<path fill="url(#left)" d="M274 1035 Q257 1015 246 978 L43 271 C34 241 53 216 85 216 H260 Q321 216 343 278 L476 660 Z"/>
<path fill="url(#right)" d="M804 660 L937 278 Q959 216 1020 216 Q1035 216 1047 228 L1225 395 Q1242 411 1235 432 L1028 978 Q1016 1015 996 1035 Z"/>
<path fill="url(#turn)" d="M1017 216 Q1035 216 1047 228 L1225 395 Q1242 411 1235 432 L1129 712 L1012 632 Z"/>
<path fill="url(#front)" d="M273 1034 L462 619 L640 359 L818 619 L997 1034 Q972 1064 927 1064 H882 Q827 1064 794 1007 L640 733 L481 1007 Q449 1064 393 1064 H345 Q303 1064 273 1034 Z"/>
<path fill="url(#corner)" d="M1015 216 Q1034 214 1049 228 L1227 395 Q1238 405 1237 418 Q1234 406 1213 406 H1084 C1050 406 1034 385 1034 354 V243 Q1034 217 1015 216 Z"/>"""

# Geometric outlines for 文页. No local font is required in the exported lockup.
WORD = """<g fill="{ink}">
<path d="M1783 273 L1891 246 L1935 369 L1828 396 Z
 M1463 400 H2256 V500 H1463 Z
 M1601 540 L1705 507 Q1778 742 2265 938 L2198 1041 Q1704 823 1601 540 Z
 M2008 477 H2130 Q2027 841 1525 1042 L1456 949 Q1898 784 2008 477 Z"/>
<path d="M2379 292 H3158 V390 H2820 L2789 477 H3083 V855 H2975 V571 H2561 V855 H2453 V477 H2671 L2700 390 H2379 Z
 M2712 632 H2822 V685 Q2822 943 2434 1040 L2374 943 Q2712 877 2712 679 Z
 M2810 899 L2875 820 Q3059 890 3168 963 L3098 1050 Q2967 961 2810 899 Z"/>
</g>"""


def artwork(lockup=False, dark=False):
    width = 3232 if lockup else 1280
    text = WORD.format(ink="#F4F8FF" if dark else "#122042") if lockup else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 1280" '
            f'width="{width}" height="1280" role="img" aria-label="文页 WenYe">\n'
            + MARK + text + '\n</svg>\n')
