import argparse
import huggingface_hub
import json
import os
import time
from huggingface_hub.constants import HUGGINGFACE_HUB_CACHE
from huggingface_hub.file_download import repo_folder_name
from pathlib import Path

FUNCTIONS = [huggingface_hub.snapshot_download]
FUNCTIONS = {func.__name__: func for func in FUNCTIONS}
RETRY_DELAY = 30


def set_token(token: str) -> None:
    """

    Set the Hugging Face token from a literal value or token file path.

    """
    token_path = Path(token)
    if token_path.is_file():
        os.environ['HF_TOKEN'] = token_path.read_text().strip()
    else:
        os.environ['HF_TOKEN'] = token


def load_config(path: str | Path) -> list[dict]:
    """

    Load the caching configuration list from a JSON file.

    """
    data = Path(path).read_text()
    data = json.loads(data)
    return data


def do_cache(data: list[dict]) -> None:
    """

    Cache each configured repository, retrying on failure.

    """
    for datum in data:
        repo_id = datum['repo_id']
        revision = datum.get('revision', 'main')
        print(f'Caching "{repo_id}" [{revision}]...')
        function = FUNCTIONS[datum.pop('function')]

        while True:
            try:
                path = function(**datum)
                print(f'Cached to "{path}".')
                break
            except Exception as exception:
                print(f'Error caching "{repo_id}": {repr(exception)}. Will retry in {RETRY_DELAY} seconds...')
                time.sleep(RETRY_DELAY)


def run(path_config: str | Path) -> None:
    """

    Load the configuration file and cache its repositories.

    """
    data = load_config(path_config)
    do_cache(data)


def main() -> None:
    """

    Command-line entrypoint for the caching tool.

    """
    parser = argparse.ArgumentParser(description="Cache AI artifacts")
    parser.add_argument('--config', help='Path of config file', required=True)
    parser.add_argument('--token', help='Token for HuggingFace API (can be a path or a string)')

    args = parser.parse_args()

    if args.token:
        set_token(args.token)

    run(args.config)


def tag_model(repo_id: str, tag: str) -> str:
    """

    Tag a model repository

    """
    api = huggingface_hub.HfApi()
    return api.create_tag(repo_id, tag=tag, repo_type='model')


def get_hf_cache_path(repo_id: str, tag: str | None = None) -> str:
    """

    Get the local cache path for the specified repository and tag.

    """
    tag = tag or 'main'
    path_base = os.path.join(HUGGINGFACE_HUB_CACHE, repo_folder_name(repo_id=repo_id, repo_type='model'))
    ref_path = os.path.join(path_base, "refs", tag)
    if os.path.isfile(ref_path):
        with open(ref_path) as f:
            commit_hash = f.read()
    else:
        raise FileNotFoundError(ref_path)

    path = os.path.join(path_base, "snapshots", commit_hash)
    return path
