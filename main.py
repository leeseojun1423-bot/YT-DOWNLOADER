import os
import threading

import certifi
from kivy.app import App
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.progressbar import ProgressBar
from kivy.uix.textinput import TextInput
from kivy.utils import platform

import yt_dlp

os.environ["SSL_CERT_FILE"] = certifi.where()


def pick_output_dir():
    """쓰기 가능한 저장 폴더를 고른다. (공용 Download -> 앱 전용 폴더 순)"""
    candidates = []
    if platform == "android":
        try:
            from android.permissions import Permission, request_permissions
            request_permissions([
                Permission.WRITE_EXTERNAL_STORAGE,
                Permission.READ_EXTERNAL_STORAGE,
            ])
        except Exception:
            pass
        candidates.append("/storage/emulated/0/Download/YTAudio")
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            base = activity.getExternalFilesDir(None).getAbsolutePath()
            candidates.append(os.path.join(base, "audio"))
        except Exception:
            pass
    candidates.append(os.path.join(os.path.expanduser("~"), "YTAudio"))

    for path in candidates:
        try:
            os.makedirs(path, exist_ok=True)
            test = os.path.join(path, ".write_test")
            with open(test, "w") as f:
                f.write("ok")
            os.remove(test)
            return path
        except Exception:
            continue
    return None


class Root(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=20, spacing=15, **kwargs)

        self.url_input = TextInput(
            hint_text="유튜브 링크를 붙여넣으세요",
            multiline=False,
            size_hint_y=None,
            height=120,
        )
        self.button = Button(text="오디오 추출", size_hint_y=None, height=140)
        self.button.bind(on_release=self.start_download)
        self.bar = ProgressBar(max=100, value=0, size_hint_y=None, height=30)
        self.status = Label(text="링크를 넣고 버튼을 누르세요", halign="center")
        self.status.bind(size=lambda w, s: setattr(w, "text_size", (s[0], None)))

        self.add_widget(self.url_input)
        self.add_widget(self.button)
        self.add_widget(self.bar)
        self.add_widget(self.status)

    def set_status(self, text, progress=None):
        def _update(dt):
            self.status.text = text
            if progress is not None:
                self.bar.value = progress
        Clock.schedule_once(_update)

    def set_busy(self, busy):
        def _update(dt):
            self.button.disabled = busy
        Clock.schedule_once(_update)

    def start_download(self, *args):
        url = self.url_input.text.strip()
        if not url:
            self.set_status("링크를 입력해 주세요", 0)
            return
        self.set_busy(True)
        self.set_status("준비 중...", 0)
        threading.Thread(target=self.download, args=(url,), daemon=True).start()

    def download(self, url):
        out_dir = pick_output_dir()
        if out_dir is None:
            self.set_status("저장 가능한 폴더가 없어요. 저장소 권한을 확인해 주세요", 0)
            self.set_busy(False)
            return

        def hook(d):
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                done = d.get("downloaded_bytes") or 0
                pct = (done / total * 100) if total else 0
                self.set_status("다운로드 중... %d%%" % pct, pct)
            elif d.get("status") == "finished":
                self.set_status("마무리 중...", 100)

        opts = {
            "format": "bestaudio[ext=m4a]/bestaudio/best",
            "outtmpl": os.path.join(out_dir, "%(title)s.%(ext)s"),
            "noplaylist": True,
            "progress_hooks": [hook],
            "quiet": True,
            "no_warnings": True,
        }

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
                path = ydl.prepare_filename(info)
            self.set_status("완료!\n%s" % path, 100)
        except Exception as e:
            self.set_status("실패: %s" % str(e)[:200], 0)
        finally:
            self.set_busy(False)


class YTAudioApp(App):
    def build(self):
        self.title = "YT Audio"
        return Root()


if __name__ == "__main__":
    YTAudioApp().run()
