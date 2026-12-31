# RefLint for Windows 11

## One-time setup by IT

Install Docker Desktop with Linux containers and confirm company licensing. For WSL 2 (recommended, including Windows 11 Home), enable hardware virtualization and run `wsl --install --no-distribution` in Administrator PowerShell. Restart Windows, then run `wsl --update` and `wsl --version` (WSL 2.1.5 or newer). If WSL is already installed, start with the update. Install Docker Desktop with the WSL 2 backend and enable Use the WSL 2 based engine under Settings > General. A separate Ubuntu installation is optional. For Windows 11 Pro or Enterprise on Intel or AMD without WSL, enable hardware virtualization, Hyper-V and Containers, restart, then install Docker Desktop for all users with the Hyper-V backend. Enable Docker Desktop startup at sign-in. Python and pip are installed inside the editor image. Allow sufficient disk for both images and Docker storage. Start with at least 8 GB allocated to Docker and check memory under load.

1. Open Docker Desktop once and complete its setup. Check that `docker compose version` works.
2. Extract the editor ZIP to a permanent writable folder such as `C:\RefLint`. Use a simple ASCII path without percent or exclamation marks. Run **Install RefLint.cmd** as the editor, in their own Windows account.
3. The installer builds the editor image, downloads both GROBID models and waits for all three to respond. The first setup can take several minutes. Close the installer after it reports ready. Docker restarts the containers when its engine starts. If upgrading, stop the old RefLint service and ask IT to remove its old RefLint editor.cmd entry from shell:startup. Reuse the existing Docker project name if older containers occupy the model ports, or stop those old containers before installing.
4. Open https://carbonmagics.com/reflint/ and select Get one-time code. Copy the code from the local tab into the editor, then select Connect. Allow local network access if prompted. Codes expire after five minutes. Pair again after refreshing or opening another tab. Local account sign-in is optional for encrypted saves.
5. For deployment, back up existing content in public_html/reflint/. Extract RefLint-Hostinger.zip there with index.html at the folder root. The page communicates with the laptop over loopback. Never upload the Windows package or manuscripts.

## Word for the web

For a downloaded copy, sign in at https://word.cloud.microsoft/ in Edge or Chrome with an account that can save to OneDrive. Select Upload a file and choose the reviewed DOCX. This uploads a copy to Microsoft. Opening it requires no add-in or certificate.

## Hosted Word add-in

After publishing the site, use the supplied RefLint-Word.xml manifest. In Word for the web, open a test copy and choose **Home → Add-ins → More Add-ins → My Add-ins → Manage My Add-ins → Upload My Add-in** if available. Select the manifest and confirm. An administrator can distribute the manifest centrally for eligible Microsoft 365 accounts. Use the hosted manifest, which points to https://carbonmagics.com/reflint/taskpane.html.

In RefLint, choose **Get one-time code**. If Word blocks the link, open http://127.0.0.1:8767/pair/word directly in a separate browser tab. Paste the code into the pane and select **Connect**. This pairing is separate from the web editor. If the browser blocks the connection inside Word, use the full web editor and ask IT to check local network access for the embedded pane. Do not disable browser security. The hosted pane uses public HTTPS. The companion tries HTTP on port 8767 first and HTTPS on 8769 if needed. See the optional certificate setup below.

For each model, scan a test copy of both manuscripts. Verify the reference counts, apply one formatting suggestion, check the targeted rescan and use **Revert last edit**. Confirm that Word restores the original text and formatting. The live Word host and Windows browser permissions must be checked before rollout.

## Word desktop on Windows

Use a licensed, updated Microsoft 365 desktop installation. Sign in at https://m365.cloud.microsoft/apps with the licensed account, select Install apps and run the installer. Open Word and activate it. If Microsoft Edge WebView2 Runtime is missing in Settings > Apps > Installed apps, install the Evergreen Bootstrapper from https://developer.microsoft.com/en-us/microsoft-edge/webview2/ and restart Word.

For the sidebar, ask IT to deploy RefLint-Word.xml through Microsoft 365 Integrated apps. For a pilot, IT can place the XML alone in a restricted network share. In Word select File > Options > Trust Center > Trust Center Settings > Trusted Add-in Catalogs. Enter the UNC path, select Add catalog and Show in Menu, then restart Word. Open Home > Add-ins > More Add-ins > Shared Folder, select RefLint and Add. Use the Word pairing code above. If the old localhost:8765 pane opens, ask IT to replace the older manifest.

## Optional local HTTPS with mkcert

Use only when IT confirms the browser or Word needs HTTPS to reach the laptop. A local certificate does not override blocked network permissions. Install mkcert using `winget install --id FiloSottile.mkcert --exact` and check the version below. With IT approval, run these commands in PowerShell after installing RefLint. Use a new folder and keep the root CA key private. Only the leaf certificate and its key belong in Docker.

```powershell
mkcert -install
$dir = Join-Path $env:LOCALAPPDATA 'RefLint-TLS'
New-Item -ItemType Directory -Path $dir -ErrorAction Stop
Set-Location $dir
mkcert -cert-file localhost.pem -key-file localhost-key.pem localhost 127.0.0.1
docker run --rm --network none --user 0 -v "reflint_editor-tls:/out" -v "$($dir):/in:ro" reflint-editor sh -c 'umask 077; cp /in/localhost.pem /in/localhost-key.pem /out/ && chown nobody /out/localhost*.pem'
docker restart reflint-editor-1
```

Check https://127.0.0.1:8769/health for editor_bridge true without a certificate warning. Keep using the Word code from http://127.0.0.1:8767/pair/word. Each laptop needs its own certificate. Do not distribute the private key or root CA.

## Troubleshooting mkcert

WinGet can register the portable package before a terminal sees its command alias. Close all terminal windows and open a fresh PowerShell under the same Windows user. Run these checks.

```powershell
winget list --id FiloSottile.mkcert --exact
Get-Command mkcert -All
mkcert -version
```

If WinGet lists it but PowerShell cannot find it, check the user and machine aliases.

```powershell
$links = @("$env:LOCALAPPDATA\Microsoft\WinGet\Links", "$env:ProgramFiles\WinGet\Links")
foreach ($folder in $links) {
    $exe = Join-Path $folder 'mkcert.exe'
    if (Test-Path $exe) { & $exe -version }
}
```

If the full path works, add that Links folder to the user's Path through Windows Environment Variables, then reopen PowerShell. If neither alias exists, ask IT to repair the WinGet installation under the same account. The version command only checks the executable. Installing a trusted local certificate authority is a separate operation and requires organizational approval.

[WinGet package manifest](https://raw.githubusercontent.com/microsoft/winget-pkgs/master/manifests/f/FiloSottile/mkcert/1.4.4/FiloSottile.mkcert.installer.yaml) · [Word web add-in upload](https://learn.microsoft.com/en-us/office/dev/add-ins/testing/sideload-office-add-ins-for-testing) · [Edge network permissions](https://learn.microsoft.com/en-us/deployedge/ms-edge-local-network-access)

## Windows acceptance test

Restart Windows and sign in. Without starting anything manually, run `docker compose -p reflint exec -T editor python -m reflint.container_health` from the installation folder. Expect ready for CRF, deep and RefLint. Open https://carbonmagics.com/reflint/ and pair the laptop. The editor remains on the Hostinger URL. Scan the Seelan proof and Mishra manuscript with each engine, checking for 28 and 47 references respectively. Approve a change, download and reopen each copy in Word. The Mishra test requires approval to disconnect the linked chart in the copy. Check that the chart retains its values. Verify the original files are untouched. Crossref is optional and sends bibliographic queries externally.

If the editor fails to open, check Docker Desktop and local ports 8767, 18070 and 18071. If a different copy of RefLint is already using 8767, close it before continuing. To stop RefLint, run `docker compose -p reflint stop editor crf deep`. To resume, run the installer again. The Docker volume retains the Crossref cache.

[Docker Desktop on Windows](https://docs.docker.com/desktop/setup/install/windows-install/) · [Docker Desktop licensing](https://docs.docker.com/subscription-billing/desktop-license/)
