import os
import requests
import moviepy.editor as mp
from pydub import AudioSegment
import subprocess
import shutil


def synthesize_audio_openvoice(text, output_path="output.wav", speaker_wav=None):
    """Generate speech using OpenVoice."""
    openvoice_dir = "./OpenVoice"
    input_file = os.path.join(openvoice_dir, "input.txt")
    output_dir = os.path.join(openvoice_dir, "output")
    generated_file = os.path.join(output_dir, "output.wav")

    # prepare input text
    os.makedirs(openvoice_dir, exist_ok=True)
    with open(input_file, "w", encoding="utf-8") as f:
        f.write(text)

    # remove old outputs
    if os.path.exists(output_dir):
        shutil.rmtree(output_dir)

    # build the command
    command = ["python", "infer.py", "--text_file", "input_file"]
    if speaker_wav:
        command += ["--ref_audio", speaker_wav]

    # run the model
    subprocess.run(command, cwd=openvoice_dir, check=True)

    # check and copy generated file
    if not os.path.exists(generated_file):
        raise FileNotFoundError("OpenVoice output.wav oluşturulamadı.")

    shutil.copy(generated_file, output_path)
    return output_path


def download_pexels_videos(api_key, search_terms, total_videos, max_duration):
    headers = {"Authorization": api_key}
    clips, downloaded_ids = [], set()

    # Her terimden en az 1 video indir
    term_counts = {term: 1 for term in search_terms}
    remaining = total_videos - len(search_terms)

    # Kalan videoları sırayla dağıt
    i = 0
    while remaining > 0:
        term = search_terms[i % len(search_terms)]
        term_counts[term] += 1
        remaining -= 1
        i += 1

    page_dict = {term: 1 for term in search_terms}

    for term in search_terms:
        videos_needed = term_counts[term]
        downloaded = 0
        while downloaded < videos_needed:
            page = page_dict[term]
            print(f"📥 [PEXELS] '{term}' terimiyle, sayfa {page} indiriliyor...")
            response = requests.get(
                f"https://api.pexels.com/videos/search?query={term}&per_page=10&page={page}",
                headers=headers).json()
            page_dict[term] += 1
            for video in response.get("videos", []):
                vid_id = video["id"]
                if vid_id in downloaded_ids:
                    continue
                best = max(video["video_files"], key=lambda f: f["width"] * f["height"])
                link = best["link"]
                fname = f"pexels_{term}_{vid_id}.mp4"
                print(f"✅ [PEXELS] Video indirildi → Terim: '{term}' | Sayfa: {page} | Dosya: {fname}")
                with open(fname, 'wb') as f:
                    f.write(requests.get(link).content)
                clip = mp.VideoFileClip(fname).without_audio()
                clip = clip.subclip(0, min(clip.duration, max_duration))
                clips.append(clip)
                downloaded_ids.add(vid_id)
                downloaded += 1
                if downloaded >= videos_needed:
                    break
    return clips

def download_pixabay_videos(api_key, search_terms, total_videos, max_duration):
    clips, downloaded_ids = [], set()

    term_counts = {term: 1 for term in search_terms}
    remaining = total_videos - len(search_terms)

    i = 0
    while remaining > 0:
        term = search_terms[i % len(search_terms)]
        term_counts[term] += 1
        remaining -= 1
        i += 1

    page_dict = {term: 1 for term in search_terms}

    for term in search_terms:
        videos_needed = term_counts[term]
        downloaded = 0
        while downloaded < videos_needed:
            page = page_dict[term]
            print(f"📥 [PIXABAY] '{term}' terimiyle, sayfa {page} indiriliyor...")
            response = requests.get(
                f"https://pixabay.com/api/videos/?key={api_key}&q={term}&per_page=10&page={page}").json()
            page_dict[term] += 1
            for hit in response.get("hits", []):
                vid_id = hit["id"]
                if vid_id in downloaded_ids:
                    continue
                link = hit["videos"]["large"]["url"]
                fname = f"pixabay_{term}_{vid_id}.mp4"
                print(f"✅ [PIXABAY] Video indirildi → Terim: '{term}' | Sayfa: {page} | Dosya: {fname}")
                with open(fname, 'wb') as f:
                    f.write(requests.get(link).content)
                clip = mp.VideoFileClip(fname).without_audio()
                clip = clip.subclip(0, min(clip.duration, max_duration))
                clips.append(clip)
                downloaded_ids.add(vid_id)
                downloaded += 1
                if downloaded >= videos_needed:
                    break
    return clips

def create_final_video(text, pexels_terms, pixabay_terms, pexels_api_key, pixabay_api_key, speaker_wav, music_path, total_pexels, total_pixabay, channel_name, intro_path, max_duration):
    text = text.lower()
    tts_path = synthesize_audio_openvoice(text, speaker_wav=speaker_wav)
    audio = AudioSegment.from_wav(tts_path)
    audio_duration = audio.duration_seconds

    intro_clip = mp.VideoFileClip(intro_path)
    if intro_clip.duration == 0:
        print("⚠️ Intro videosu geçersiz.")
        return
    target_size = (intro_clip.w, intro_clip.h)

    pexels_clips = download_pexels_videos(pexels_api_key, pexels_terms, total_pexels, max_duration)
    pixabay_clips = download_pixabay_videos(pixabay_api_key, pixabay_terms, total_pixabay, max_duration)

    all_clips = pexels_clips + pixabay_clips
    if not all_clips:
        print("⚠️ Uygun video bulunamadı.")
        return
    all_clips = [clip.resize(target_size).set_fps(30) for clip in all_clips]
    video_part = mp.concatenate_videoclips(all_clips).set_duration(audio_duration)

    narration = mp.AudioFileClip(tts_path)
    music = mp.AudioFileClip(music_path).fx(mp.afx.audio_loop, duration=video_part.duration).volumex(0.2)
    audio_mix = mp.CompositeAudioClip([narration, music])
    video_part = video_part.set_audio(audio_mix)

    channel_text = mp.TextClip(channel_name, fontsize=42, color='white').set_position(("left", "top")).set_duration(video_part.duration)
    video_with_text = mp.CompositeVideoClip([video_part, channel_text], size=target_size).set_fps(30)

    intro_clip = intro_clip.resize(target_size).set_fps(30).without_audio()
    final_video = mp.concatenate_videoclips([intro_clip, video_with_text], method="compose")

    final_video.write_videofile("final_output.mp4", codec="libx264", audio_codec="aac", fps=30, preset="ultrafast")

# MAIN
if __name__ == "__main__":
    script = input("🎙️ Metni giriniz: ").strip()
    max_duration = int(input("⏱️ Her video sahnesi maksimum kaç saniye sürsün?: "))
    px_count = int(input("🔍 Kaç PEXELS terimi girilecek? "))
    pexels_terms = [input(f"PEXELS #{i+1}: ") for i in range(px_count)]
    pexels_total = int(input("🎬 Kaç PEXELS videosu indirilecek? "))

    pb_count = int(input("🔍 Kaç PIXABAY terimi girilecek? "))
    pixabay_terms = [input(f"PIXABAY #{i+1}: ") for i in range(pb_count)]
    pixabay_total = int(input("🎬 Kaç PIXABAY videosu indirilecek? "))

    channel_name = input("🧿 Sol üst köşe kanal adı: ")
    
    
    clone_choice = input("🗣️ Ses klonlama yapmak ister misiniz? (1: Hayır, 2: Evet): ").strip()
    speaker = None
    if clone_choice == "2":
        speaker_dir = "speaker"
        speaker_files = [f for f in os.listdir(speaker_dir) if f.endswith(".wav")]
        print("\n🎤 Speaker dosyaları:")
        for idx, s in enumerate(speaker_files):
            print(f"{idx+1}: {s}")
        choice = int(input("🎤 Dosya numarası: "))
        speaker = os.path.join(speaker_dir, speaker_files[choice - 1])



    music_dir = "background_music"
    music_files = [f for f in os.listdir(music_dir) if f.endswith((".mp3", ".wav"))]
    print("\n🎼 Müzikler:")
    for idx, m in enumerate(music_files):
        print(f"{idx+1}: {m}")
    music_path = os.path.join(music_dir, music_files[int(input("🎵 Müzik numarası: ")) - 1])

    intro_dir = "intro"
    intro_files = [f for f in os.listdir(intro_dir) if f.endswith(".mp4")]
    print("\n🎬 Intro videolar:")
    for idx, intro in enumerate(intro_files):
        print(f"{idx+1}: {intro}")
    intro_path = os.path.join(intro_dir, intro_files[int(input("🎬 Intro seçimi: ")) - 1])

    PEXELS_API_KEY = "8HNvrWqpnMqhF171CeqjBJl2Dr2iFp9dSttl5soiUdarEzujMqZSpUCW"
    PIXABAY_API_KEY = "50221480-2eee5515499dbb8bc7bad49ce"

    create_final_video(
        script, pexels_terms, pixabay_terms,
        pexels_api_key=PEXELS_API_KEY,
        pixabay_api_key=PIXABAY_API_KEY,
        speaker_wav=speaker,
        music_path=music_path,
        total_pexels=pexels_total,
        total_pixabay=pixabay_total,
        channel_name=channel_name,
        intro_path=intro_path,
        max_duration=max_duration
    )
