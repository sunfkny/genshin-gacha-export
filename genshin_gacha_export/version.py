from importlib.metadata import version


def release_tag(project_version: str) -> str:
    # uv 会去掉 MMddHHmm 开头的零，历史发布标签保留八位时间戳。
    if project_version.count(".") == 3:
        game, stamp = project_version.rsplit(".", 1)
        if stamp.isdecimal():
            return f"v{game}.{stamp.zfill(8)}"
    return f"v{project_version}"


VERSION = release_tag(version("genshin-gacha-export"))

if __name__ == "__main__":
    print(VERSION)
