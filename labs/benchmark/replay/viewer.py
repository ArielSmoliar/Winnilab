"""Reuse M21 Reliability Studio's event timeline, inspector and comparison shell."""
from pathlib import Path

from labs.bring.bring import studio
from .case import verify


def render(data):
    verify(data)
    # Keep the packaged M21 reservation demo byte-stable. Reuse its components,
    # substituting the benchmark controller at the start of UI event binding.
    page = studio.render([data])
    marker = '$("export").onclick = '
    if page.count(marker) != 1 or page.count("</script>") != 2:
        raise ValueError("review updated Studio entrypoint")
    header, suffix = page.split(marker)
    script = Path(__file__).with_name("viewer.js").read_text(encoding="utf-8")
    header = header.replace("connect-src 'self'", "connect-src 'none'")
    header = header.replace("</style>", """
#tabs button,button,select {min-height:44px}
aside p,label,#scope {font-size:14px}
#timeline button {min-height:45px}
#timeline {max-height:none}
#verify {height:auto}
#scope {line-height:1.6}
#checks .fail,#checks .pass {flex-shrink:0}
</style>""")
    return header + script + "\n</script>" + suffix.split("</script>", 1)[1]
