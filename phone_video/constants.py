"""文件类型、MIME 与编码相关的常量。"""

VIDEO_EXT = {
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".ts", ".m2ts", ".flv",
    ".webm", ".m4v", ".rmvb", ".rm", ".mpg", ".mpeg", ".3gp",
}


IMAGE_EXT = {
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp",
    ".tif", ".tiff", ".avif", ".jfif",
}


PDF_EXT = {".pdf"}


BROWSER_OK = {".mp4", ".webm", ".m4v", ".mov"}


UNSUPPORTED_VIDEO = {
    "mpeg4", "mpeg2video", "mpeg1video", "msmpeg4v3", "wmv1", "wmv2", "wmv3",
    "vc1", "rv30", "rv40", "h263", "flv1", "theora", "dnxhd", "prores",
}


MIME = {
    ".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/mp4",
    ".webm": "video/webm", ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo", ".ts": "video/mp2t", ".flv": "video/x-flv",
    ".wmv": "video/x-ms-wmv", ".rmvb": "application/vnd.rn-realmedia-vbr",
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".jfif": "image/jpeg",
    ".png": "image/png", ".gif": "image/gif", ".bmp": "image/bmp",
    ".webp": "image/webp", ".avif": "image/avif",
    ".tif": "image/tiff", ".tiff": "image/tiff",
}
