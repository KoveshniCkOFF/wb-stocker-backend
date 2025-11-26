# yandex_tts_working.py - РАБОЧИЙ ТЕСТ YANDEX TTS FREE
import os
import time
from yandex_tts_free import YandexFreeTTS

class WorkingYandexTTS:
    def __init__(self, voice="oksana", emotion="neutral"):
        self.name = f"🎯 Yandex TTS ({voice} {emotion})"
        self.voice = voice
        self.emotion = emotion
        self.tts = YandexFreeTTS()
        self.working = False
        
        # Голоса из документации библиотеки
        self.available_voices = {
            "oksana": "Оксана (женский)",
            "jane": "Джейн (женский)",
            "omazh": "Омаж (женский)", 
            "zahar": "Захар (мужской)",
            "ermil": "Ермил (мужской)",
            "levitan": "Левитан (мужской)",
            "ermilv2": "Ермил v2 (мужской)",
            "zaharv2": "Захар v2 (мужской)",
        }
        
        # Эмоции
        self.available_emotions = {
            "neutral": "Нейтральный",
            "good": "Доброжелательный",
            "evil": "Злой",
        }
    
    def synthesize(self, text):
        """Синтез через рабочую библиотеку"""
        try:
            # Создаем временную папку
            temp_dir = "temp_tts"
            if not os.path.exists(temp_dir):
                os.makedirs(temp_dir)
            
            temp_file = f"temp_{self.voice}_{self.emotion}.mp3"
            temp_path = os.path.join(temp_dir, temp_file)
            
            print(f"      🔊 Yandex TTS ({self.voice} {self.emotion}): '{text[:30]}...'")
            
            # Генерируем речь
            self.tts.generate_speech_ya(temp_dir, temp_file, text, self.voice, self.emotion)
            
            # Читаем файл
            if os.path.exists(temp_path):
                with open(temp_path, 'rb') as f:
                    audio_data = f.read()
                
                # Удаляем временный файл
                os.remove(temp_path)
                
                if len(audio_data) > 1000:
                    print(f"      ✅ Успех: {len(audio_data)} байт")
                    return audio_data
                else:
                    print(f"      ❌ Мало данных: {len(audio_data)} байт")
                    return None
            else:
                print("      ❌ Файл не создан")
                return None
                
        except Exception as e:
            print(f"      ❌ Ошибка: {e}")
            return None
    
    def test_synthesis(self, text):
        """Тестовый синтез с замером времени"""
        try:
            print(f"   🚀 Запускаем {self.name}...")
            start_time = time.time()
            audio_data = self.synthesize(text)
            end_time = time.time()
            
            if audio_data and len(audio_data) > 1000:
                self.working = True
                return {
                    'success': True,
                    'audio_data': audio_data,
                    'time': end_time - start_time,
                    'size': len(audio_data)
                }
            else:
                return {
                    'success': False,
                    'error': f'Мало данных: {len(audio_data) if audio_data else 0} байт'
                }
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

def test_all_yandex_voices():
    """Тестируем все голоса Яндекс TTS"""
    print("🎯 ТЕСТ YANDEX TTS FREE (РАБОЧАЯ БИБЛИОТЕКА)")
    print("=" * 60)
    
    # Тестовый текст
    test_text = "Привет! Это тест синтеза речи через Яндекс TTS. Слушайте и выбирайте лучший голос."
    
    # Основные голоса для теста
    voices_to_test = [
        ("oksana", "neutral"),    # Основной женский
        ("jane", "neutral"),      # Альтернативный женский
        ("omazh", "neutral"),     # Еще один женский
        ("zahar", "neutral"),     # Мужской
        ("ermil", "neutral"),     # Мужской
        ("levitan", "neutral"),   # Левитан (мужской)
        ("oksana", "good"),       # Оксана доброжелательная
        ("zahar", "good"),        # Захар доброжелательный
    ]
    
    results = []
    
    for voice, emotion in voices_to_test:
        tts = WorkingYandexTTS(voice=voice, emotion=emotion)
        
        voice_name = f"{voice}" + (f" ({emotion})" if emotion != "neutral" else "")
        print(f"\n🔊 ТЕСТ: Яндекс TTS {voice_name}")
        print("-" * 50)
        
        result = tts.test_synthesis(test_text)
        
        if result['success']:
            print(f"   ✅ УСПЕХ: {result['time']:.1f} сек, {result['size']} байт")
            
            # Сохраняем аудио файл
            filename = f"yandex_{voice}_{emotion}.mp3"
            with open(filename, 'wb') as f:
                f.write(result['audio_data'])
            print(f"   💾 Файл: {filename}")
            
            results.append({
                'name': f"Яндекс {voice} {emotion}",
                'voice': voice,
                'emotion': emotion,
                'filename': filename,
                'time': result['time'],
                'size': result['size'],
                'working': True
            })
        else:
            print(f"   ❌ ОШИБКА: {result['error']}")
            results.append({
                'name': f"Яндекс {voice} {emotion}",
                'voice': voice,
                'emotion': emotion,
                'working': False,
                'error': result['error']
            })
    
    # Вывод результатов
    print("\n" + "=" * 60)
    print("📊 РЕЗУЛЬТАТЫ YANDEX TTS:")
    print("=" * 60)
    
    working_voices = [r for r in results if r['working']]
    
    if working_voices:
        print(f"\n✅ РАБОЧИЕ ГОЛОСА ({len(working_voices)}):")
        for i, voice in enumerate(working_voices, 1):
            print(f"{i}. {voice['name']}")
            print(f"   ⏱️  {voice['time']:.1f} сек | 📁 {voice['filename']}")
    
    print(f"\n🎯 Все доступные голоса:")
    tts = WorkingYandexTTS()
    for voice, description in tts.available_voices.items():
        status = "✅" if any(v['voice'] == voice for v in working_voices) else "❌"
        print(f"   {status} {voice}: {description}")
    
    return working_voices

def quick_test():
    """Быстрый тест одного голоса"""
    print("🚀 БЫСТРЫЙ ТЕСТ YANDEX TTS")
    
    try:
        from yandex_tts_free import YandexFreeTTS
        
        test_text = "Привет! Яндекс TTS работает отлично! Это тестовое сообщение."
        
        tts = YandexFreeTTS()
        
        # Создаем папку для вывода
        output_dir = "test_output"
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        # Тестируем основной женский голос
        tts.generate_speech_ya(output_dir, 'quick_test.mp3', test_text, 'oksana')
        
        # Проверяем что файл создан
        file_path = os.path.join(output_dir, 'quick_test.mp3')
        if os.path.exists(file_path):
            file_size = os.path.getsize(file_path)
            print(f"✅ Успех! Файл: {file_path}")
            print(f"📊 Размер: {file_size} байт")
            return True
        else:
            print("❌ Файл не создан")
            return False
            
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        return False

def install_yandex_tts_free():
    """Установка рабочей библиотеки"""
    print("📦 Устанавливаем yandex-tts-free...")
    
    try:
        # Пробуем установить через pip
        os.system("pip install yandex-tts-free")
        print("✅ Библиотека установлена!")
        return True
        
    except Exception as e:
        print(f"❌ Ошибка установки: {e}")
        return False

if __name__ == "__main__":
    print("🎯 YANDEX TTS FREE - РАБОЧЕЕ ТЕСТИРОВАНИЕ")
    print("Используем найденную рабочую библиотеку!")
    print()
    
    # Сначала быстрый тест
    print("🧪 Быстрый тест...")
    if quick_test():
        print("\n" + "=" * 50)
        # Если быстрый тест прошел, запускаем полный
        results = test_all_yandex_voices()
        
        if results:
            print(f"\n🎉 Yandex TTS работает! Создано {len(results)} файлов.")
            print("🎵 Прослушайте и выберите лучший голос!")
            print("\n💡 Рекомендации:")
            print("• oksana - основной женский голос")
            print("• jane - альтернативный женский") 
            print("• zahar/ermil - мужские голоса")
            print("• levitan - глубокий мужской")
        else:
            print("\n😞 Полный тест не сработал.")
    else:
        print("\n❌ Быстрый тест не сработал.")
        print("Пробуем установить библиотеку...")
        if install_yandex_tts_free():
            print("Попробуйте запустить тест снова!")