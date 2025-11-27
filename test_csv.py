import subprocess
import json

def is_audio_active(url):
    try:
        result = subprocess.run([
            "ffprobe", "-v", "quiet", "-print_format", "json", 
            "-show_streams", url
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=8)

        data = json.loads(result.stdout)

        # No streams → stream caído
        if "streams" not in data:
            return False

        # Buscar audio
        for s in data["streams"]:
            if s.get("codec_type") == "audio":
                # bitrate o sample_rate indican si hay flujo real
                if s.get("bit_rate") or s.get("sample_rate"):
                    return True

        return False
    except:
        return False


# Test
url = "rtmp://91.199.82.244/live/livestream"
print(is_audio_active(url))
