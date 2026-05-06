import os
import io
import json
from datetime import datetime, timezone, timedelta

from dotenv import load_dotenv
load_dotenv()

import isodate
from flask import Flask, render_template, request, jsonify, send_file
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

app = Flask(__name__)

API_KEY = os.environ.get("YOUTUBE_API_KEY")
YOUTUBE_API_SERVICE_NAME = "youtube"
YOUTUBE_API_VERSION = "v3"


def get_youtube_client():
    return build(YOUTUBE_API_SERVICE_NAME, YOUTUBE_API_VERSION, developerKey=API_KEY)


def format_views(count):
    """再生回数を日本語表記に変換"""
    if count is None:
        return "非公開"
    count = int(count)
    if count >= 100_000_000:
        val = count / 100_000_000
        s = f"{val:.1f}".rstrip("0").rstrip(".")
        return f"{s}億回"
    if count >= 10_000_000:
        val = count / 10_000
        return f"{val:.0f}万回"
    if count >= 1_000_000:
        val = count / 10_000
        return f"{val:.1f}万回"
    if count >= 100_000:
        val = count / 10_000
        return f"{val:.1f}万回"
    if count >= 10_000:
        val = count / 10_000
        return f"{val:.1f}万回"
    return f"{count:,}回"


def format_likes(count):
    """いいね数を日本語表記に変換"""
    if count is None:
        return "非公開"
    count = int(count)
    if count >= 10_000:
        val = count / 10_000
        return f"{val:.1f}万"
    return f"{count:,}"


def parse_duration_seconds(iso_duration):
    """ISO 8601 duration を秒数に変換"""
    try:
        return int(isodate.parse_duration(iso_duration).total_seconds())
    except Exception:
        return 0


def classify_video_length(seconds):
    """動画の長さを分類"""
    if seconds < 60:
        return "short"
    if seconds >= 420:
        return "long"
    return "middle"


def get_engagement_level(view_count, subscriber_count):
    """エンゲージメント率の段階を返す"""
    if subscriber_count is None or subscriber_count == 0:
        return None
    ratio = view_count / subscriber_count
    if ratio >= 3.0:
        return 5
    if ratio >= 1.5:
        return 4
    if ratio >= 0.8:
        return 3
    if ratio >= 0.4:
        return 2
    if ratio >= 0.1:
        return 1
    return 0


def get_period_cutoff(period):
    """期間フィルターのカットオフ日時を返す"""
    now = datetime.now(timezone.utc)
    if period == "1m":
        return now - timedelta(days=30)
    if period == "2m":
        return now - timedelta(days=60)
    if period == "6m":
        return now - timedelta(days=180)
    if period == "1y":
        return now - timedelta(days=365)
    return None


def search_videos(query, max_results=50):
    """YouTube Search APIで動画IDを取得"""
    youtube = get_youtube_client()
    search_response = youtube.search().list(
        q=query,
        part="id",
        maxResults=max_results,
        type="video",
        order="relevance",
    ).execute()

    video_ids = [item["id"]["videoId"] for item in search_response.get("items", [])]
    return video_ids


def get_video_details(video_ids):
    """動画の詳細情報をバッチ取得"""
    if not video_ids:
        return []
    youtube = get_youtube_client()
    videos_response = youtube.videos().list(
        part="snippet,statistics,contentDetails",
        id=",".join(video_ids),
        maxResults=50,
    ).execute()
    return videos_response.get("items", [])


def get_channel_subscribers(channel_ids):
    """チャンネルの登録者数をバッチ取得"""
    if not channel_ids:
        return {}
    youtube = get_youtube_client()
    result = {}
    # APIは最大50件ずつ
    channel_ids = list(set(channel_ids))
    for i in range(0, len(channel_ids), 50):
        batch = channel_ids[i:i+50]
        channels_response = youtube.channels().list(
            part="statistics",
            id=",".join(batch),
            maxResults=50,
        ).execute()
        for item in channels_response.get("items", []):
            stats = item.get("statistics", {})
            hidden = stats.get("hiddenSubscriberCount", False)
            if hidden:
                result[item["id"]] = None
            else:
                sub_str = stats.get("subscriberCount")
                result[item["id"]] = int(sub_str) if sub_str else None
    return result


def build_video_data(video_item, subscriber_count):
    """動画アイテムから表示用データを構築"""
    snippet = video_item.get("snippet", {})
    stats = video_item.get("statistics", {})
    content = video_item.get("contentDetails", {})

    view_count_raw = int(stats.get("viewCount", 0)) if stats.get("viewCount") else 0
    like_count_raw = stats.get("likeCount")
    like_count_int = int(like_count_raw) if like_count_raw else None

    duration_iso = content.get("duration", "PT0S")
    duration_seconds = parse_duration_seconds(duration_iso)
    length_type = classify_video_length(duration_seconds)

    engagement_level = get_engagement_level(view_count_raw, subscriber_count)

    published_at_str = snippet.get("publishedAt", "")
    try:
        published_dt = datetime.fromisoformat(published_at_str.replace("Z", "+00:00"))
        published_display = published_dt.strftime("%Y年%m月%d日")
    except Exception:
        published_dt = None
        published_display = "不明"

    tags = snippet.get("tags", [])[:10]

    # duration display
    mins, secs = divmod(duration_seconds, 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        duration_display = f"{hours}:{mins:02d}:{secs:02d}"
    else:
        duration_display = f"{mins}:{secs:02d}"

    return {
        "id": video_item["id"],
        "title": snippet.get("title", ""),
        "description": snippet.get("description", ""),
        "channel_name": snippet.get("channelTitle", ""),
        "channel_id": snippet.get("channelId", ""),
        "published_at": published_at_str,
        "published_display": published_display,
        "published_dt": published_dt.isoformat() if published_dt else None,
        "thumbnail": snippet.get("thumbnails", {}).get("medium", {}).get("url", ""),
        "view_count": view_count_raw,
        "view_count_display": format_views(view_count_raw),
        "like_count": like_count_int,
        "like_count_display": format_likes(like_count_int),
        "tags": tags,
        "duration_seconds": duration_seconds,
        "duration_display": duration_display,
        "length_type": length_type,
        "subscriber_count": subscriber_count,
        "engagement_level": engagement_level,
        "url": f"https://www.youtube.com/watch?v={video_item['id']}",
    }


def apply_filters(videos, length_filter, period_filter, engagement_filter):
    """フィルタリング処理"""
    filtered = []
    cutoff = get_period_cutoff(period_filter)

    for v in videos:
        # 長さフィルター
        if length_filter == "short" and v["length_type"] != "short":
            continue
        if length_filter == "long" and v["length_type"] != "long":
            continue

        # 期間フィルター
        if cutoff and v["published_dt"]:
            try:
                pub = datetime.fromisoformat(v["published_dt"])
                if pub.tzinfo is None:
                    pub = pub.replace(tzinfo=timezone.utc)
                if pub < cutoff:
                    continue
            except Exception:
                pass

        # エンゲージメント率フィルター
        if engagement_filter and engagement_filter != "0":
            eng_level = v["engagement_level"]
            if eng_level is None:
                # 登録者数非公開は全段階で表示
                pass
            elif str(eng_level) != str(engagement_filter):
                continue

        filtered.append(v)

    return filtered[:30]


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/search", methods=["POST"])
def search():
    try:
        data = request.get_json()
        query = (data.get("query") or "").strip()
        length_filter = data.get("length_filter", "all")
        period_filter = data.get("period_filter", "all")
        engagement_filter = data.get("engagement_filter", "0")

        if not query:
            return jsonify({"error": "検索ワードを入力してください"}), 400

        # 検索
        video_ids = search_videos(query, max_results=50)
        if not video_ids:
            return jsonify({"videos": [], "message": "検索結果が見つかりませんでした"})

        # 動画詳細取得
        video_items = get_video_details(video_ids)

        # チャンネル登録者数取得
        channel_ids = [item.get("snippet", {}).get("channelId", "") for item in video_items]
        subscriber_map = get_channel_subscribers(channel_ids)

        # データ構築
        videos = []
        for item in video_items:
            channel_id = item.get("snippet", {}).get("channelId", "")
            sub_count = subscriber_map.get(channel_id)
            videos.append(build_video_data(item, sub_count))

        # フィルタリング
        filtered = apply_filters(videos, length_filter, period_filter, engagement_filter)

        return jsonify({"videos": filtered, "total": len(filtered)})

    except HttpError as e:
        error_content = json.loads(e.content.decode())
        reason = error_content.get("error", {}).get("errors", [{}])[0].get("reason", "")
        if e.resp.status == 403 and "quotaExceeded" in reason:
            return jsonify({"error": "APIクォータを超過しました。しばらく待ってから再試行してください。"}), 429
        if e.resp.status == 400:
            return jsonify({"error": f"APIリクエストエラー: {reason}"}), 400
        return jsonify({"error": f"YouTube APIエラー: {e.resp.status} - {reason}"}), 500
    except Exception as e:
        return jsonify({"error": f"サーバーエラー: {str(e)}"}), 500


@app.route("/export", methods=["POST"])
def export_excel():
    try:
        data = request.get_json()
        videos = data.get("videos", [])

        if not videos:
            return jsonify({"error": "エクスポートするデータがありません"}), 400

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "YouTube検索結果"

        # ヘッダースタイル
        header_fill = PatternFill(start_color="007AFF", end_color="007AFF", fill_type="solid")
        header_font = Font(name="Yu Gothic", bold=True, color="FFFFFF", size=11)
        header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
        border = Border(
            left=Side(style="thin", color="CCCCCC"),
            right=Side(style="thin", color="CCCCCC"),
            top=Side(style="thin", color="CCCCCC"),
            bottom=Side(style="thin", color="CCCCCC"),
        )

        headers = [
            "タイトル", "チャンネル名", "公開日", "再生回数", "いいね数",
            "動画時間", "長さ区分", "エンゲージメント段階", "チャンネル登録者数",
            "タグ", "説明", "URL"
        ]
        col_widths = [40, 20, 12, 12, 10, 10, 10, 16, 16, 30, 50, 40]

        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = header_align
            cell.border = border
            ws.column_dimensions[get_column_letter(col_idx)].width = col_widths[col_idx - 1]

        ws.row_dimensions[1].height = 30

        # データ行スタイル
        data_font = Font(name="Yu Gothic", size=10)
        data_align = Alignment(vertical="top", wrap_text=True)
        alt_fill = PatternFill(start_color="F0F7FF", end_color="F0F7FF", fill_type="solid")

        length_labels = {"short": "ショート(1分未満)", "long": "ロング(7分以上)", "middle": "ミドル"}
        eng_labels = {
            None: "不明", 0: "範囲外", 1: "段階1", 2: "段階2",
            3: "段階3", 4: "段階4", 5: "段階5"
        }

        for row_idx, video in enumerate(videos, start=2):
            row_fill = alt_fill if row_idx % 2 == 0 else None
            row_data = [
                video.get("title", ""),
                video.get("channel_name", ""),
                video.get("published_display", ""),
                video.get("view_count_display", ""),
                video.get("like_count_display", ""),
                video.get("duration_display", ""),
                length_labels.get(video.get("length_type"), ""),
                eng_labels.get(video.get("engagement_level"), "不明"),
                f"{int(video['subscriber_count']):,}人" if video.get("subscriber_count") else "非公開",
                ", ".join(video.get("tags", [])),
                video.get("description", "")[:300],
                video.get("url", ""),
            ]
            for col_idx, value in enumerate(row_data, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.font = data_font
                cell.alignment = data_align
                cell.border = border
                if row_fill:
                    cell.fill = row_fill

            ws.row_dimensions[row_idx].height = 60

        # URLをハイパーリンクに
        for row_idx in range(2, len(videos) + 2):
            url_cell = ws.cell(row=row_idx, column=12)
            url_cell.hyperlink = url_cell.value
            url_cell.font = Font(name="Yu Gothic", size=10, color="007AFF", underline="single")

        # ウィンドウ枠の固定
        ws.freeze_panes = "A2"

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)

        now_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"youtube_results_{now_str}.xlsx"

        return send_file(
            output,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name=filename,
        )

    except Exception as e:
        return jsonify({"error": f"Excel出力エラー: {str(e)}"}), 500


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
