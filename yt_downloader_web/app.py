import os
import yt_dlp
from flask import Flask, render_template, request, Response
import logging
import shutil
import urllib.parse

app = Flask(__name__)
DOWNLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'downloads')

if not os.path.exists(DOWNLOAD_FOLDER):
    os.makedirs(DOWNLOAD_FOLDER)

logging.basicConfig(level=logging.INFO)

# Priority: Environment variable > system PATH > local tools directory
FFMPEG_PATH = os.environ.get('FFMPEG_PATH') or shutil.which('ffmpeg')
if not FFMPEG_PATH:
    local_ffmpeg = '/home/jules/tools/ffmpeg/ffmpeg'
    if os.path.exists(local_ffmpeg):
        FFMPEG_PATH = local_ffmpeg

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/download', methods=['POST'])
def download():
    url = request.form.get('url')
    if not url:
        return "URL gerekli", 400

    ydl_opts = {
        'format': 'bestaudio/best',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'outtmpl': os.path.join(DOWNLOAD_FOLDER, '%(title)s.%(ext)s'),
        'quiet': True,
        'no_warnings': True,
    }

    if FFMPEG_PATH:
        ydl_opts['ffmpeg_location'] = FFMPEG_PATH

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if 'requested_downloads' in info:
                mp3_filename = info['requested_downloads'][0]['filepath']
            else:
                base_filename = ydl.prepare_filename(info)
                mp3_filename = os.path.splitext(base_filename)[0] + '.mp3'

            if not os.path.exists(mp3_filename):
                 base_name = os.path.splitext(os.path.basename(mp3_filename))[0]
                 for f in os.listdir(DOWNLOAD_FOLDER):
                     if f.startswith(base_name) and f.endswith('.mp3'):
                         mp3_filename = os.path.join(DOWNLOAD_FOLDER, f)
                         break

            def generate():
                try:
                    if os.path.exists(mp3_filename):
                        with open(mp3_filename, 'rb') as f:
                            yield from f
                finally:
                    if os.path.exists(mp3_filename):
                        os.remove(mp3_filename)

            original_filename = os.path.basename(mp3_filename)
            # Use RFC 6266 for safe filename encoding in headers
            encoded_filename = urllib.parse.quote(original_filename)

            return Response(
                generate(),
                mimetype='audio/mpeg',
                headers={
                    "Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}"
                }
            )
    except Exception as e:
        app.logger.error(f"Download error: {e}")
        return f"Hata: {str(e)}", 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
