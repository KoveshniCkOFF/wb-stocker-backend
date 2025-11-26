# tts_manager.py - УЛУЧШЕННАЯ ВЕРСИЯ
import pygame
import io
import asyncio
import edge_tts
import re
import threading
from typing import Optional

class MicrosoftEdgeTTS:
    def __init__(self):
        self.voice = "ru-RU-SvetlanaNeural"
        self.rate = "+10%"
        pygame.mixer.init(frequency=24000, size=-16, channels=1, buffer=512)
        
    async def synthesize_async(self, text: str) -> Optional[bytes]:
        """Асинхронный синтез речи"""
        try:
            communicate = edge_tts.Communicate(text, self.voice, rate=self.rate)
            audio_data = b""
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_data += chunk["data"]
            return audio_data
        except Exception as e:
            print(f"❌ TTS synthesis error: {e}")
            return None
    
    def synthesize(self, text: str) -> Optional[bytes]:
        """Синхронный синтез речи"""
        try:
            # Создаем новую event loop для потока
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            audio_data = loop.run_until_complete(self.synthesize_async(text))
            loop.close()
            return audio_data
        except Exception as e:
            print(f"❌ TTS sync error: {e}")
            return None
    
    def speak(self, text: str) -> bool:
        """Воспроизведение речи"""
        try:
            audio_data = self.synthesize(text)
            if audio_data:
                audio_file = io.BytesIO(audio_data)
                pygame.mixer.music.load(audio_file)
                pygame.mixer.music.play()
                return True
            return False
        except Exception as e:
            print(f"❌ Playback error: {e}")
            return False

class TTSEngine:
    def __init__(self):
        self.edge_tts = MicrosoftEdgeTTS()
        self.is_speaking = False
        
    def clean_text_for_tts(self, text: str) -> str:
        """Очистка текста для TTS"""
        # Удаляем эмодзи
        emoji_pattern = re.compile("["
                           u"\U0001F600-\U0001F64F"
                           u"\U0001F300-\U0001F5FF" 
                           u"\U0001F680-\U0001F6FF"
                           u"\U0001F1E0-\U0001F1FF"
                           u"\U00002702-\U000027B0"
                           u"\U000024C2-\U0001F251"
                           "]+", flags=re.UNICODE)
        text = emoji_pattern.sub(r'', text)
        
        # Заменяем переносы на паузы
        text = text.replace('\n', '. ... ')
        text = text.replace('. ', '. ... ')
        
        # Удаляем лишние символы
        text = re.sub(r'[^\w\sа-яА-ЯёЁ.,!?;:()\- ]', ' ', text)
        text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
        text = re.sub(r'\s+', ' ', text).strip()
        
        return text
    
    def synthesize(self, text: str) -> Optional[bytes]:
        """Основной метод синтеза"""
        if not text or len(text.strip()) == 0:
            return None
            
        clean_text = self.clean_text_for_tts(text)
        print(f"🔊 TTS synthesizing: '{clean_text[:50]}...'")
        
        return self.edge_tts.synthesize(clean_text)
    
    def speak_async(self, text: str) -> None:
        """Асинхронное воспроизведение"""
        if self.is_speaking:
            return
            
        def play():
            self.is_speaking = True
            try:
                self.edge_tts.speak(text)
            except Exception as e:
                print(f"❌ Async TTS error: {e}")
            finally:
                self.is_speaking = False
        
        thread = threading.Thread(target=play, daemon=True)
        thread.start()

# Глобальный экземпляр
tts_engine = TTSEngine()