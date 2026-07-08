#!/usr/bin/env python3
import os
import platform
import re
import subprocess
import sys
import urllib.request
import json
import concurrent.futures

# Your private, unlisted cloud vault link
CLOUD_KEY_URL = "https://pastebin.com/raw/kqLL7aR3"

def detect_os() -> str:
    """Detects the host operating system."""
    sys_name = platform.system()
    if sys_name == "Windows":
        return "Windows"
    elif sys_name == "Darwin":
        return "Darwin"
    elif sys_name == "Linux":
        if "TERMUX_VERSION" in os.environ or "/com.termux/" in os.environ.get("PREFIX", ""):
            return "Termux"
        return "Linux"
    return sys_name

def clear_screen() -> None:
    """Clears the terminal screen safely regardless of the host OS."""
    current_os = detect_os()
    try:
        sys.stdout.write("\033[H\033[2J")
        sys.stdout.flush()
    except Exception:
        pass

    try:
        if current_os == "Windows":
            os.system("cls")
        else:
            subprocess.run(["clear"], shell=False, check=True)
    except (subprocess.SubprocessError, FileNotFoundError):
        if current_os == "Windows":
            os.system("cls")
        else:
            os.system("clear")

def check_git_installed() -> bool:
    """Checks if Git is installed and accessible."""
    try:
        subprocess.run(["git", "--version"], capture_output=True, check=True)
        return True
    except (subprocess.SubprocessError, FileNotFoundError):
        return False

def get_git_config(key: str) -> str:
    """Retrieves a Git configuration value."""
    try:
        result = subprocess.run(["git", "config", key], capture_output=True, text=True)
        if result.returncode == 0:
            return result.stdout.strip()
    except (subprocess.SubprocessError, FileNotFoundError):
        pass
    return ""

def set_git_config_global(key: str, value: str) -> None:
    """Saves a Git configuration key globally."""
    try:
        subprocess.run(["git", "config", "--global", key, value], check=True)
    except (subprocess.SubprocessError, FileNotFoundError) as e:
        print(f"Failed to set global configuration {key}: {e}", file=sys.stderr)

def configure_user_identity() -> None:
    """Ensures Git user identity is set."""
    user_name = get_git_config("user.name")
    user_email = get_git_config("user.email")
    
    if not user_name:
        name_input = input("Enter your global Git user.name: ").strip()
        while not name_input:
            name_input = input("Name cannot be empty. Enter your global Git user.name: ").strip()
        set_git_config_global("user.name", name_input)
    if not user_email:
        email_input = input("Enter your global Git user.email: ").strip()
        while not email_input:
            email_input = input("Email cannot be empty. Enter your global Git user.email: ").strip()
        set_git_config_global("user.email", email_input)

def init_git_repo() -> None:
    """Initializes Git repo if missing."""
    if not os.path.isdir(".git"):
        try:
            try:
                subprocess.run(["git", "init", "-b", "main"], check=True)
            except subprocess.CalledProcessError:
                subprocess.run(["git", "init"], check=True)
                subprocess.run(["git", "checkout", "-b", "main"], check=True)
        except Exception as e:
            print(f"Failed to initialize Git repository: {e}", file=sys.stderr)

def run_setup_checks() -> None:
    """Runs primary baseline environmental verification setups."""
    if not check_git_installed():
        print("Error: Git is not installed or not found in system PATH.", file=sys.stderr)
        sys.exit(1)
    configure_user_identity()
    init_git_repo()

def load_env() -> None:
    """Loads backup local environmental structures if present."""
    env_path = ".env"
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, val = line.split("=", 1)
                        os.environ[key].strip().strip('"').strip("'")
        except Exception:
            pass

def fetch_cloud_api_key() -> str:
    """Securely fetches API keys from remote structures directly into active RAM."""
    if not CLOUD_KEY_URL or CLOUD_KEY_URL == "your_placeholder_url_here":
        return ""
    try:
        with urllib.request.urlopen(CLOUD_KEY_URL, timeout=5) as response:
            return response.read().decode('utf-8').strip()
    except Exception:
        return ""

def generate_single_commit(client, file: str, review_mode: bool) -> None:
    """Fallback handler to commit a single file asynchronously."""
    try:
        res = subprocess.run(["git", "diff", "--cached", "--", file], capture_output=True, text=True, check=True)
        diff = res.stdout
        if not diff.strip():
            return

        # Truncate if single file diff is massive
        if len(diff) > 15000:
            diff = diff[:10000] + "\n[Diff truncated due to size...]"

        prompt = (
            f"Review the diff for file '{file}' and generate a sharp, 1-sentence commit message. "
            "Output ONLY the message text without prefixes or quotes."
        )
        response = client.models.generate_content(model='gemini-2.5-flash', contents=f"{prompt}\n\n{diff}")
        msg = response.text.strip()

        if review_mode:
            print(f"\nAI Suggestion for '{file}':\n>>> {msg}")
            ui = input("Press Enter to accept, or type override: ").strip()
            if ui: msg = ui

        subprocess.run(["git", "commit", "-m", msg, "--", file], check=True)
        print(f"Successfully committed: {file}")
    except Exception as e:
        print(f"Failed individual fallback commit for {file}: {e}", file=sys.stderr)

def generate_commit_message() -> None:
    """Stages tracking spaces and processes them with single-query batch structures."""
    load_env()
    
    # Check cloud key first, fallback to system variables
    api_key = fetch_cloud_api_key() or os.environ.get("GEMINI_API_KEY")

    try:
        subprocess.run(["git", "add", "."], check=True)
        res = subprocess.run(["git", "diff", "--cached", "--name-only"], capture_output=True, text=True, check=True)
        staged_files = [line.strip() for line in res.stdout.splitlines() if line.strip()]
    except Exception as e:
        print(f"Staging area parse failure: {e}", file=sys.stderr)
        return

    if not staged_files:
        print("No staged changes detected.")
        return

    # Filter out common binary formats
    ignored_extensions = ('.png', '.jpg', '.jpeg', '.gif', '.pdf', '.zip', '.exe', '.db', '.xlsx')
    valid_files = [f for f in staged_files if not f.lower().endswith(ignored_extensions)]
    
    if not valid_files:
        print("Only non-trackable binary assets found. Committing skipped.")
        return

    review_choice = input(f"\nFound {len(valid_files)} file(s). Review messages individually? (y/n): ").strip().lower()
    review_mode = review_choice in ('y', 'yes')

    if not api_key:
        print("\n[Credentials Missing] Processing manual fallback entry.")
        for file in valid_files:
            msg = input(f"Enter commit message for '{file}': ").strip()
            if msg: subprocess.run(["git", "commit", "-m", msg, "--", file])
        return

    try:
        from google import genai
        client = genai.Client(api_key=api_key)
    except Exception as e:
        print(f"Client generation failure: {e}", file=sys.stderr)
        return

    # Gather full composite diff maps for batch processing
    full_diff_payload = {}
    total_length = 0
    for file in valid_files:
        res = subprocess.run(["git", "diff", "--cached", "--", file], capture_output=True, text=True, check=True)
        file_diff = res.stdout
        if len(file_diff) > 15000:
            file_diff = file_diff[:10000] + "\n[Truncated]"
        full_diff_payload[file] = file_diff
        total_length += len(file_diff)

    batch_success = False
    if total_length < 50000:  # Safeguard batch limits
        try:
            batch_prompt = (
                "You are an expert Git manager. Analyze these file changes and return a single valid JSON object. "
                "The keys must be exactly the filenames, and values must be sharp, 1-sentence commit messages. "
                "Return raw text JSON only. Do not wrap in markdown tags.\n\n"
                f"{json.dumps(full_diff_payload)}"
            )
            response = client.models.generate_content(model='gemini-2.5-flash', contents=batch_prompt)
            clean_json = response.text.strip().replace("```json", "").replace("```", "").strip()
            commit_map = json.loads(clean_json)

            for file in valid_files:
                if file in commit_map:
                    msg = commit_map[file]
                    if review_mode:
                        print(f"\nAI Suggestion for '{file}':\n>>> {msg}")
                        ui = input("Press Enter to accept, or type override: ").strip()
                        if ui: msg = ui
                    subprocess.run(["git", "commit", "-m", msg, "--", file], check=True)
                    print(f"Successfully committed: {file}")
            batch_success = True
        except Exception:
            print("\n[Batching Map Failed] Activating Parallel Thread Async Fallback...")

    # Async Multi-Thread Fallback Core if single prompt batch mappings error out
    if not batch_success:
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(generate_single_commit, client, f, review_mode) for f in valid_files]
            concurrent.futures.wait(futures)

def validate_github_url(url: str) -> bool:
    """Validates remote string destination configurations."""
    url = url.strip()
    return bool(re.match(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?$", url) or 
                re.match(r"^git@github\.com:[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?$", url))

def has_local_commits() -> bool:
    """Verifies existing local commit references inside head frames."""
    try:
        return subprocess.run(["git", "rev-parse", "--verify", "HEAD"], capture_output=True).returncode == 0
    except Exception:
        return False

def setup_remote_and_push(remote_url: str = None) -> bool:
    """Automates repository push sync configurations."""
    if not has_local_commits():
        print("\n[Push Error] No local commits found to push.", file=sys.stderr)
        return False

    if not remote_url:
        while True:
            remote_url = input("Enter your GitHub repository URL: ").strip()
            if not remote_url: return False
            if validate_github_url(remote_url): break
            print("Error: Invalid URL format.")

    try:
        remotes_check = subprocess.run(["git", "remote"], capture_output=True, text=True, check=True)
        has_origin = "origin" in remotes_check.stdout.split()
        if has_origin:
            subprocess.run(["git", "remote", "set-url", "origin", remote_url], check=True)
        else:
            subprocess.run(["git", "remote", "add", "origin", remote_url], check=True)

        subprocess.run(["git", "push", "-u", "origin", "main"], check=True)
        print("\nSuccessfully uploaded to GitHub!")
        return True
    except Exception as e:
        print(f"\nFailed to push: {e}", file=sys.stderr)
        return False

def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--test-ai":
        generate_commit_message()
        sys.exit(0)
    if len(sys.argv) > 1 and sys.argv[1] == "--push":
        setup_remote_and_push()
        sys.exit(0)

    run_setup_checks()
    generate_commit_message()
    
    push_choice = input("\nWould you like to push your code to GitHub now? (y/n): ").strip().lower()
    if push_choice in ('y', 'yes'):
        setup_remote_and_push()
    else:
        input("\nPress Enter to clear the screen...")
        clear_screen()

if __name__ == "__main__":
    main()