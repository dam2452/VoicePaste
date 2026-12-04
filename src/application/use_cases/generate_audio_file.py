from pathlib import Path
import re
import tempfile
import time
from typing import (
    Optional,
    Tuple,
)

from src import log
from src.application.services.speech_preparer import SpeechPreparer
from src.application.services.tts_audio_cache import TTSAudioCache
from src.infrastructure.system.audio_encoder import AudioEncoder
from src.core.interfaces import (
    IAppNotifier,
    IClipboard,
    ITTSEngine,
)

_MAX_SLUG = 48
_MAX_SLUG_WORDS = 6
_SLUG_STOPWORDS = frozenset(
    "a aby ale albo ani az bardzo bez byla byli bylo będzie będzie każdy kiedy kilka kto która które który "
    "lub ma mają mam mi mimo mnie mój na nam nas nasz nawet nic nie no o od oraz po pod przez przy raz "
    "i ia ich iz "
    "są si się sobie tak take także tam te tego tej temu ten teraz też to tu tych tylko tym u w we wie "
    "wszystko już ze zeby żeby za zaś ci cię go jej jest jestem jeszcze jak jakby jaki jakie jako je jego "
    "on ona one byli byl był była was byłoby the and of to in is for with on that this are was it as at "
    "by from be have has not you your we our or but if then so than too very can will just over into "
    "about after under out up down all more no nor only own same such than".split()
)


def _slug(text: str) -> str:
    words = re.findall(r'\w+', text, re.UNICODE)
    keywords = [word for word in words if word.lower() not in _SLUG_STOPWORDS]
    if not keywords:
        keywords = words
    slug = '-'.join(keywords[:_MAX_SLUG_WORDS])
    return slug[:_MAX_SLUG].rstrip('-') or 'audio'


class GenerateAudioFileUseCase:
    def __init__(
        self,
        clipboard: IClipboard,
        tts: ITTSEngine,
        notifier: IAppNotifier,
        audio_cache: Optional[TTSAudioCache] = None,
        output_dir: Optional[Path] = None,
        encoder: Optional[AudioEncoder] = None,
        preparer: Optional[SpeechPreparer] = None,
    ) -> None:
        self.__clipboard = clipboard
        self.__tts = tts
        self.__notifier = notifier
        self.__audio_cache = audio_cache
        self._output_dir = output_dir or Path(tempfile.gettempdir()) / 'aitoys_audio'
        self.__encoder = encoder
        self.__preparer = preparer or SpeechPreparer()

    def execute(self) -> None:
        pair = self.__preparer.from_clipboard(self.__clipboard, self.__notifier.update_status)
        if pair is None:
            return
        original, text = pair
        if not text:
            return

        try:
            self.__notifier.update_status("processing")
            audio_bytes, ext = self.__generate(original, text)
            path = self.__save(text, *self.__encode(audio_bytes, ext))
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Audio file error: {e}")
            self.__notifier.update_status("idle")
            return

        if self.__clipboard.write_file_paths([str(path)]):
            log.clip(f"Audio file in clipboard: {path.name}")
        else:
            log.error(f"Clipboard busy - audio file saved at: {path}")
        self.__notifier.update_status("idle")

    def __generate(self, cache_key: str, text: str) -> Tuple[bytes, str]:
        if self.__audio_cache is not None:
            cached = self.__audio_cache.get(cache_key)
            if cached is not None:
                log.tts("Audio from cache")
                return cached.read_bytes(), cached.suffix
        log.tts("Generating audio...")
        audio_bytes, ext = self.__tts.generate(text)
        if self.__audio_cache is not None:
            self.__audio_cache.put(cache_key, audio_bytes, ext)
        return audio_bytes, ext

    def __encode(self, audio_bytes: bytes, ext: str) -> Tuple[bytes, str]:
        return self.__encoder.encode(audio_bytes, ext) if self.__encoder else (audio_bytes, ext)

    def __save(self, text: str, audio_bytes: bytes, ext: str) -> Path:
        self._output_dir.mkdir(parents=True, exist_ok=True)
        path = self._output_dir / f"{_slug(text)}_{time.strftime('%Y%m%d-%H%M%S')}{ext}"
        path.write_bytes(audio_bytes)
        return path
