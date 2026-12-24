# Does a packed program reach the internet on this computer? tools/try_build.py packs this small one the same way and runs it, on Fedora, Arch and
# Macs too: there OpenSSL looks for certificates where the computer that built it had them. The last line is "with: True" when all is well.
import os
import urllib.error
import urllib.request

import poe1_system


def reached():
    urllib.request.install_opener(None)            # Python keeps the certificates of the first request; the program sets them before that
    try:
        urllib.request.urlopen("https://api.github.com/repos/Tooshort14/PoERoller", timeout=20).read()
    except urllib.error.HTTPError:
        return True                                # it answered, if only "too many questions": the connection is fine
    except Exception as e:
        return repr(e)
    return True


print("without our certificates:", reached())
poe1_system.certificates(os.environ)
print("using", os.environ["SSL_CERT_FILE"])
print("with:", reached())
