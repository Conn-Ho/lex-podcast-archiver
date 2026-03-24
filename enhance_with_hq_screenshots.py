import requests
from bs4 import BeautifulSoup
import os
import re
import time
import subprocess
import json
from urllib.parse import urljoin, urlparse, parse_qs
from PIL import Image

def sanitize_filename(filename):
    """清理文件名中的非法字符"""
    filename = re.sub(r'[\\/*?:"<>|]', "", filename)
    return filename[:200]

def download_file(url, path, description="文件"):
    """下载文件"""
    try:
        print(f"    正在下载{description}: {url}")
        response = requests.get(url, stream=True, timeout=60)
        if response.status_code == 200:
            with open(path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            file_size = os.path.getsize(path) / 1024
            print(f"    ✓ {description}下载完成 ({file_size:.1f}KB)")
            return True
        else:
            print(f"    ✗ {description}下载失败: HTTP {response.status_code}")
            return False
    except Exception as e:
        print(f"    ✗ {description}下载出错: {e}")
        return False

def get_youtube_video_id(url):
    """从 YouTube URL 提取视频 ID"""
    if not url:
        return None
    parsed = urlparse(url)
    if 'youtube.com' in parsed.netloc:
        query = parse_qs(parsed.query)
        return query.get('v', [None])[0]
    elif 'youtu.be' in parsed.netloc:
        return parsed.path.lstrip('/')
    return None

def download_youtube_hq_thumbnails(video_url, save_dir):
    """使用 yt-dlp 下载 YouTube 高质量缩略图（只下载一张最高质量的）"""
    video_id = get_youtube_video_id(video_url)
    if not video_id:
        print("    ⚠ 无法提取视频 ID")
        return []

    print(f"    正在使用 yt-dlp 获取高清缩略图...")

    downloaded = []

    try:
        # 使用 yt-dlp 获取视频信息，获取所有可用的缩略图URL
        info_cmd = [
            'yt-dlp',
            '--skip-download',
            '--dump-json',
            video_url
        ]

        info_result = subprocess.run(info_cmd, capture_output=True, text=True, timeout=30)
        if info_result.returncode == 0:
            video_info = json.loads(info_result.stdout)
            thumbnails = video_info.get('thumbnails', [])

            # 过滤出高质量的缩略图（宽度 >= 640）
            hq_thumbnails = [t for t in thumbnails if t.get('width', 0) >= 640]

            # 按分辨率排序，只获取最高质量的一张
            hq_thumbnails.sort(key=lambda x: x.get('width', 0) * x.get('height', 0), reverse=True)

            if hq_thumbnails:
                thumb = hq_thumbnails[0]
                url = thumb.get('url')
                width = thumb.get('width', 0)
                height = thumb.get('height', 0)

                if url:
                    filename = f'cover_hq.jpg'
                    filepath = os.path.join(save_dir, filename)

                    if download_file(url, filepath, f"高清封面 {width}×{height}"):
                        downloaded.append(filepath)
                        print(f"    ✓ 下载了最高质量封面")

    except subprocess.TimeoutExpired:
        print(f"    ⚠ yt-dlp 超时")
    except Exception as e:
        print(f"    ⚠ yt-dlp 出错: {e}")

    return downloaded

def combine_images_vertically(img1_path, img2_path, output_path):
    """垂直组合两张图片（上下排列）"""
    try:
        img1 = Image.open(img1_path)
        img2 = Image.open(img2_path)

        # 获取两张图片的尺寸
        width1, height1 = img1.size
        width2, height2 = img2.size

        # 使用较大的宽度
        max_width = max(width1, width2)

        # 如果宽度不同，调整图片大小
        if width1 != max_width:
            new_height1 = int(height1 * max_width / width1)
            img1 = img1.resize((max_width, new_height1), Image.Resampling.LANCZOS)
            height1 = new_height1

        if width2 != max_width:
            new_height2 = int(height2 * max_width / width2)
            img2 = img2.resize((max_width, new_height2), Image.Resampling.LANCZOS)
            height2 = new_height2

        # 创建新图片（上下拼接）
        combined = Image.new('RGB', (max_width, height1 + height2))
        combined.paste(img1, (0, 0))
        combined.paste(img2, (0, height1))

        # 保存组合图片
        combined.save(output_path, 'JPEG', quality=90)

        return True
    except Exception as e:
        print(f"    ⚠ 组合图片失败: {e}")
        return False

def extract_video_frames(video_url, save_dir, num_frames=6):
    """使用 yt-dlp + ffmpeg 提取视频关键帧（高清截图，带字幕），并两两组合"""
    video_id = get_youtube_video_id(video_url)
    if not video_id:
        return []

    print(f"    正在提取视频关键帧（这可能需要一些时间）...")

    # 创建 frames 子文件夹
    frames_dir = os.path.join(save_dir, 'frames')
    os.makedirs(frames_dir, exist_ok=True)

    try:
        # 首先获取视频时长
        info_cmd = ['yt-dlp', '--skip-download', '--dump-json', video_url]
        info_result = subprocess.run(info_cmd, capture_output=True, text=True, timeout=30)

        if info_result.returncode != 0:
            print(f"    ⚠ 无法获取视频信息")
            return []

        video_info = json.loads(info_result.stdout)
        duration = video_info.get('duration', 0)

        if duration == 0:
            print(f"    ⚠ 无法获取视频时长")
            return []

        print(f"    视频时长: {duration // 60}分{duration % 60}秒")

        # 计算截图时间点（均匀分布）
        timestamps = []
        if duration > 60:
            # 跳过开头1分钟和结尾1分钟
            interval = (duration - 120) / (num_frames + 1)
            timestamps = [60 + interval * (i + 1) for i in range(num_frames)]
        else:
            # 短视频，均匀分布
            interval = duration / (num_frames + 1)
            timestamps = [interval * (i + 1) for i in range(num_frames)]

        temp_frames = []

        # 下载视频和字幕
        temp_video = os.path.join(save_dir, 'temp_video.mp4')
        temp_subtitle = os.path.join(save_dir, 'temp_video.en.srt')

        print(f"    正在下载视频和字幕...")

        # 下载视频和字幕（选择较低质量以加快速度）
        download_cmd = [
            'yt-dlp',
            '-f', 'best[height<=720]',  # 最高720p，平衡质量和速度
            '--write-subs',  # 下载字幕
            '--sub-lang', 'en',  # 英文字幕
            '--convert-subs', 'srt',  # 转换为 srt 格式
            '-o', temp_video,
            video_url
        ]

        download_result = subprocess.run(
            download_cmd,
            capture_output=True,
            text=True,
            timeout=300  # 5分钟超时
        )

        if download_result.returncode != 0 or not os.path.exists(temp_video):
            print(f"    ⚠ 视频下载失败")
            return []

        # 检查是否下载了字幕
        has_subtitles = os.path.exists(temp_subtitle)
        if has_subtitles:
            print(f"    ✓ 视频和字幕下载完成，开始提取截图（带字幕）...")
        else:
            print(f"    ✓ 视频下载完成（无字幕），开始提取截图...")

        # 使用 ffmpeg 在指定时间点截图（临时文件）
        for i, timestamp in enumerate(timestamps, 1):
            output_file = os.path.join(frames_dir, f'temp_frame_{i:02d}.jpg')

            if has_subtitles:
                # 使用字幕过滤器烧录字幕
                # 需要转义路径中的特殊字符
                subtitle_path_escaped = temp_subtitle.replace('\\', '\\\\').replace(':', '\\:')
                ffmpeg_cmd = [
                    'ffmpeg',
                    '-ss', str(timestamp),
                    '-i', temp_video,
                    '-vf', f"subtitles='{temp_subtitle}'",
                    '-vframes', '1',
                    '-q:v', '2',  # 高质量（1-31，越小越好）
                    '-y',  # 覆盖已存在的文件
                    output_file
                ]
            else:
                # 无字幕，正常截图
                ffmpeg_cmd = [
                    'ffmpeg',
                    '-ss', str(timestamp),
                    '-i', temp_video,
                    '-vframes', '1',
                    '-q:v', '2',  # 高质量（1-31，越小越好）
                    '-y',  # 覆盖已存在的文件
                    output_file
                ]

            result = subprocess.run(
                ffmpeg_cmd,
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode == 0 and os.path.exists(output_file):
                file_size = os.path.getsize(output_file) / 1024
                print(f"    ✓ 截图 {i}/{num_frames} 完成 (时间点: {int(timestamp)}s, {file_size:.1f}KB)")
                temp_frames.append(output_file)
            else:
                print(f"    ✗ 截图 {i} 失败")

        # 删除临时视频和字幕
        if os.path.exists(temp_video):
            os.remove(temp_video)
        if os.path.exists(temp_subtitle):
            os.remove(temp_subtitle)

        # 组合图片（每两张合并为一张）
        print(f"    正在组合图片...")
        combined_frames = []
        for i in range(0, len(temp_frames), 2):
            if i + 1 < len(temp_frames):
                combined_index = (i // 2) + 1
                output_file = os.path.join(frames_dir, f'combined_{combined_index:02d}.jpg')

                if combine_images_vertically(temp_frames[i], temp_frames[i+1], output_file):
                    file_size = os.path.getsize(output_file) / 1024
                    print(f"    ✓ 组合图片 {combined_index} 完成 ({file_size:.1f}KB)")
                    combined_frames.append(output_file)

                # 删除临时单张图片
                os.remove(temp_frames[i])
                os.remove(temp_frames[i+1])

        print(f"    ✓ 清理临时文件")

        return combined_frames

    except subprocess.TimeoutExpired:
        print(f"    ⚠ 操作超时")
        return []
    except Exception as e:
        print(f"    ⚠ 提取帧出错: {e}")
        return []

def get_transcript_text(transcript_url):
    """获取文字稿内容"""
    try:
        print(f"    正在获取文字稿内容")
        response = requests.get(transcript_url, timeout=30)
        soup = BeautifulSoup(response.text, 'html.parser')

        content_div = soup.find('div', class_='entry-content')
        if content_div:
            for script in content_div(["script", "style"]):
                script.decompose()
            transcript_text = content_div.get_text(separator='\n', strip=True)
            print(f"    ✓ 文字稿获取完成")
            return transcript_text
        else:
            print(f"    ✗ 未找到文字稿内容")
            return "Transcript not found"
    except Exception as e:
        print(f"    ✗ 获取文字稿出错: {e}")
        return f"Error: {e}"

def create_notion_markdown(episode_info, podcast_dir):
    """创建 Notion 友好的 Markdown 文件"""
    transcript_path = os.path.join(podcast_dir, 'transcript.txt')
    transcript_content = ""
    if os.path.exists(transcript_path):
        with open(transcript_path, 'r', encoding='utf-8') as f:
            transcript_content = f.read()

    # 查找所有图片
    images = []
    for file in os.listdir(podcast_dir):
        if file.endswith(('.png', '.jpg', '.jpeg')) and not file.startswith('temp'):
            images.append(file)

    # 按类型分组图片
    cover_images = [f for f in images if 'cover' in f or 'yt_dlp' in f or 'youtube_hq' in f]
    frame_images = [f for f in images if 'frame_' in f]
    other_images = [f for f in images if f not in cover_images and f not in frame_images]

    markdown_content = f"""# {episode_info['title']}

## 📺 播客信息

**嘉宾**: {episode_info.get('person', 'Unknown')}

**话题**: {episode_info.get('tagline', 'N/A')}

---

## 🔗 链接

- 🎥 [观看 YouTube 视频]({episode_info['youtube_url']})
- 🎙️ [播客页面]({episode_info['episode_url']})
- 📝 [在线文字稿]({episode_info['transcript_url']})
- 🎵 [下载音频]({episode_info.get('audio_url', '#')})

---

## 🖼️ 高清封面和缩略图

"""

    # 添加封面图片
    for img in sorted(cover_images):
        markdown_content += f"![{img}](./{img})\n\n"

    if frame_images:
        markdown_content += """---

## 🎬 视频高清截图

"""
        # 添加视频帧截图
        for img in sorted(frame_images):
            markdown_content += f"![{img}](./{img})\n\n"

    markdown_content += """---

## 📄 完整文字稿

"""

    # 处理文字稿
    lines = transcript_content.split('\n')
    formatted_transcript = []

    for line in lines:
        line = line.strip()
        if not line:
            formatted_transcript.append('')
            continue
        if re.match(r'^\d+:\d+', line):
            formatted_transcript.append(f"### {line}")
        elif line.isupper() and len(line) < 50:
            formatted_transcript.append(f"**{line}**")
        else:
            formatted_transcript.append(line)

    markdown_content += '\n'.join(formatted_transcript)
    markdown_content += f"""

---

> 本内容整理自 Lex Fridman Podcast
>
> 生成时间：{time.strftime('%Y-%m-%d %H:%M:%S')}
"""

    markdown_path = os.path.join(podcast_dir, 'README.md')
    with open(markdown_path, 'w', encoding='utf-8') as f:
        f.write(markdown_content)

    print(f"    ✓ Notion Markdown 文件已创建: README.md")
    return markdown_path

def main():
    base_url = "https://lexfridman.com/podcast/"
    num_to_download = 10  # 下载10个播客
    base_dir = "Lex_Fridman_Podcasts_HQ"

    print(f"🎬 高清版播客下载器")
    print(f"开始从 {base_url} 获取播客列表...\n")

    try:
        response = requests.get(base_url, timeout=30)
        soup = BeautifulSoup(response.text, 'html.parser')

        guests = soup.find_all('div', class_='guest')
        episode_data = []

        for guest in guests:
            title_div = guest.find('div', class_='vid-title')
            person_div = guest.find('div', class_='vid-person')
            tagline_div = guest.find('div', class_='vid-tagline')

            title = "Unknown"
            person_name = ""
            tagline = ""
            youtube_url = None

            if title_div:
                title_link = title_div.find('a', href=True)
                if title_link:
                    title_text = title_link.get_text().strip()
                    if person_div:
                        person_name = person_div.get_text().strip()
                        title = f"{person_name}: {title_text}"
                    else:
                        title = title_text
                    if 'youtube.com' in title_link['href'] or 'youtu.be' in title_link['href']:
                        youtube_url = title_link['href']

            if tagline_div:
                tagline = tagline_div.get_text().strip()

            transcript_url = None
            episode_url = None

            materials_div = guest.find('div', class_='vid-materials')
            if materials_div:
                links = materials_div.find_all('a', href=True)
                for link in links:
                    link_text = link.get_text().strip().lower()
                    href = link['href']
                    if link_text == 'transcript' or 'transcript' in href:
                        transcript_url = href
                        if not transcript_url.startswith('http'):
                            transcript_url = urljoin(base_url, transcript_url)
                    elif link_text == 'episode':
                        episode_url = href
                        if not episode_url.startswith('http'):
                            episode_url = urljoin(base_url, episode_url)

            if not episode_url and transcript_url:
                episode_url = transcript_url.replace('-transcript', '')

            image_url = None
            thumb_div = guest.find('div', class_='thumb-youtube')
            if thumb_div:
                img_tag = thumb_div.find('img')
                if img_tag and 'src' in img_tag.attrs:
                    image_url = img_tag['src']

            if title != "Unknown":
                episode_data.append({
                    'title': title,
                    'person': person_name,
                    'tagline': tagline,
                    'image_url': image_url,
                    'youtube_url': youtube_url,
                    'episode_url': episode_url,
                    'transcript_url': transcript_url
                })

        print(f"找到 {len(episode_data)} 个播客")
        print(f"将下载前 {num_to_download} 个（高清版本，包含视频截图）\n")
        print(f"⚠️  注意: 提取6帧视频截图并组合成3张图片，每个播客可能需要2-5分钟\n")

        os.makedirs(base_dir, exist_ok=True)

        for i, episode in enumerate(episode_data[:num_to_download], 1):
            print(f"\n{'='*70}")
            print(f"[{i}/{num_to_download}] 处理播客...")
            print(f"  标题: {episode['title']}")

            folder_name = sanitize_filename(episode['title'])
            podcast_dir = os.path.join(base_dir, folder_name)
            os.makedirs(podcast_dir, exist_ok=True)

            print(f"  文件夹: {folder_name}\n")

            # 获取音频链接
            audio_url = None
            if episode['episode_url']:
                try:
                    print(f"  正在访问播客页面获取音频链接...")
                    ep_response = requests.get(episode['episode_url'], timeout=30)
                    ep_soup = BeautifulSoup(ep_response.text, 'html.parser')
                    audio_link = ep_soup.find('a', class_='powerpress_link_d')
                    if not audio_link:
                        audio_link = ep_soup.find('a', href=re.compile(r'\.mp3'))
                    if audio_link and 'href' in audio_link.attrs:
                        audio_url = audio_link['href']
                        print(f"  ✓ 找到音频链接")
                except Exception as e:
                    print(f"  ⚠ 获取音频链接失败: {e}")

            episode['audio_url'] = audio_url

            # 使用 yt-dlp 下载高清缩略图（只下载一张最高质量的）
            if episode['youtube_url']:
                print(f"\n  📸 开始下载高清封面和截图...")
                hq_thumbs = download_youtube_hq_thumbnails(episode['youtube_url'], podcast_dir)
                if hq_thumbs:
                    print(f"  ✓ 高清封面下载完成")

                # 提取视频帧（高清截图）
                print(f"\n  🎬 开始提取视频关键帧...")
                frames = extract_video_frames(episode['youtube_url'], podcast_dir, num_frames=6)
                print(f"  ✓ 生成了 {len(frames)} 张组合截图")

            # 下载文字稿
            if episode['transcript_url']:
                transcript_text = get_transcript_text(episode['transcript_url'])
                transcript_path = os.path.join(podcast_dir, "transcript.txt")
                with open(transcript_path, 'w', encoding='utf-8') as f:
                    f.write(transcript_text)

            # 保存信息文件
            info_path = os.path.join(podcast_dir, "info.txt")
            with open(info_path, 'w', encoding='utf-8') as f:
                f.write(f"标题: {episode['title']}\n")
                f.write(f"嘉宾: {episode['person']}\n")
                f.write(f"话题: {episode['tagline']}\n")
                f.write(f"播客页面: {episode['episode_url'] or '未找到'}\n")
                f.write(f"YouTube: {episode['youtube_url'] or '未找到'}\n")
                f.write(f"音频链接: {audio_url or '未找到'}\n")
                f.write(f"文字稿链接: {episode['transcript_url'] or '未找到'}\n")
            print(f"\n  ✓ 信息文件已保存")

            print(f"\n  ✅ 播客 '{episode['title']}' 处理完成")
            print(f"  查看文件夹: {podcast_dir}")

            if i < num_to_download:
                time.sleep(2)

        print(f"\n{'='*70}")
        print(f"🎉 完成！所有文件保存在 '{base_dir}' 文件夹中")
        print(f"\n每个播客文件夹包含：")
        print(f"  - cover_hq.jpg: 最高质量的封面图")
        print(f"  - frames/: 文件夹，包含 3 张组合截图（每张包含 2 帧上下排列）")
        print(f"  - transcript.txt: 完整文字稿")
        print(f"  - info.txt: 所有链接信息")

    except Exception as e:
        print(f"\n发生错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
