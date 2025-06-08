import whisper
import moviepy.editor as mp
from moviepy.video.VideoClip import TextClip
from moviepy.video.compositing.CompositeVideoClip import CompositeVideoClip
import matplotlib.font_manager as fm
import os

# 📁 Çalışılan klasördeki tüm .mp4 dosyalarını al
mp4_files = [f for f in os.listdir() if f.lower().endswith(".mp4")]
if not mp4_files:
    print("❌ Bu klasörde hiç .mp4 dosyası bulunamadı.")
    exit()

print("\n🎬 Mevcut video dosyaları:")
for i, filename in enumerate(mp4_files):
    print(f"{i+1}. {filename}")

try:
    video_index = int(input("\nLütfen işlenecek videonun numarasını seçin: ")) - 1
    video_path = mp4_files[video_index]
except (IndexError, ValueError):
    print("❌ Geçersiz seçim.")
    exit()

# 🌈 Renk seçimi
text_color = input("\n🎨 Altyazı rengi girin (örn: white, yellow, red, #FF00FF): ").strip()

# 🖋 Font seçimi
available_fonts = sorted(set(f.name for f in fm.fontManager.ttflist))
print("\n🖋 Kullanılabilir yazı tipleri:")
for i, font in enumerate(available_fonts):
    print(f"{i+1}. {font}")

try:
    font_index = int(input("\nKullanmak istediğiniz fontun numarasını girin: ")) - 1
    chosen_font = available_fonts[font_index]
except (IndexError, ValueError):
    print("❌ Geçersiz seçim, varsayılan Arial fontu kullanılacak.")
    chosen_font = "Arial"

# 🧠 Whisper ile transkript
print("\n🧠 Whisper modeli çalışıyor, lütfen bekleyin...")
model = whisper.load_model("medium")
result = model.transcribe(video_path, language="tr", word_timestamps=True)

# 🎞 Video yükleniyor
video = mp.VideoFileClip(video_path)
clips = [video]

# 📝 Her kelime için yazı katmanı oluştur
for segment in result["segments"]:
    for word in segment["words"]:
        text = word['word'].strip()
        start = word['start']
        end = word['end']
        duration = end - start

        if text == "":
            continue

        txt_clip = (TextClip(txt=text,
                             fontsize=70,
                             color=text_color,
                             font=chosen_font,
                             method="label")
                    .set_position("center")
                    .set_start(start)
                    .set_duration(duration)
                    .crossfadein(0.1)
                    .crossfadeout(0.1)
                    )
        clips.append(txt_clip)

# 🎥 Videoyu birleştir
final = mp.CompositeVideoClip(clips)
output_path = os.path.splitext(video_path)[0] + "_subtitled.mp4"

print(f"\n💾 Video oluşturuluyor: {output_path}")
final.write_videofile(output_path, codec="libx264", audio_codec="aac")
print("✅ Video başarıyla oluşturuldu!")
