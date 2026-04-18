# ICAN



## Getting started

To make it easy for you to get started with GitLab, here's a list of recommended next steps.

Already a pro? Just edit this README.md and make it your own. Want to make it easy? [Use the template at the bottom](#editing-this-readme)!

## Add your files

* [Create](https://docs.gitlab.com/user/project/repository/web_editor/#create-a-file) or [upload](https://docs.gitlab.com/user/project/repository/web_editor/#upload-a-file) files
* [Add files using the command line](https://docs.gitlab.com/topics/git/add_files/#add-files-to-a-git-repository) or push an existing Git repository with the following command:

```
cd existing_repo
git remote add origin https://gitlab.uni-koblenz.de/paulus/ican.git
git branch -M main
git push -uf origin main
```

## Integrate with your tools

* [Set up project integrations](https://gitlab.uni-koblenz.de/paulus/ican/-/settings/integrations)

## Collaborate with your team

* [Invite team members and collaborators](https://docs.gitlab.com/user/project/members/)
* [Create a new merge request](https://docs.gitlab.com/user/project/merge_requests/creating_merge_requests/)
* [Automatically close issues from merge requests](https://docs.gitlab.com/user/project/issues/managing_issues/#closing-issues-automatically)
* [Enable merge request approvals](https://docs.gitlab.com/user/project/merge_requests/approvals/)
* [Set auto-merge](https://docs.gitlab.com/user/project/merge_requests/auto_merge/)

## Test and Deploy

Use the built-in continuous integration in GitLab.

* [Get started with GitLab CI/CD](https://docs.gitlab.com/ci/quick_start/)
* [Analyze your code for known vulnerabilities with Static Application Security Testing (SAST)](https://docs.gitlab.com/user/application_security/sast/)
* [Deploy to Kubernetes, Amazon EC2, or Amazon ECS using Auto Deploy](https://docs.gitlab.com/topics/autodevops/requirements/)
* [Use pull-based deployments for improved Kubernetes management](https://docs.gitlab.com/user/clusters/agent/)
* [Set up protected environments](https://docs.gitlab.com/ci/environments/protected_environments/)

***

# Editing this README

When you're ready to make this README your own, just edit this file and use the handy template below (or feel free to structure it however you want - this is just a starting point!). Thanks to [makeareadme.com](https://www.makeareadme.com/) for this template.

## Suggestions for a good README

Every project is different, so consider which of these sections apply to yours. The sections used in the template are suggestions for most open source projects. Also keep in mind that while a README can be too long and detailed, too long is better than too short. If you think your README is too long, consider utilizing another form of documentation rather than cutting out information.

## Name
Choose a self-explaining name for your project.

## Description
Let people know what your project can do specifically. Provide context and add a link to any reference visitors might be unfamiliar with. A list of Features or a Background subsection can also be added here. If there are alternatives to your project, this is a good place to list differentiating factors.

## Badges
On some READMEs, you may see small images that convey metadata, such as whether or not all the tests are passing for the project. You can use Shields to add some to your README. Many services also have instructions for adding a badge.

## Visuals
Depending on what you are making, it can be a good idea to include screenshots or even a video (you'll frequently see GIFs rather than actual videos). Tools like ttygif can help, but check out Asciinema for a more sophisticated method.

## Installation
Within a particular ecosystem, there may be a common way of installing things, such as using Yarn, NuGet, or Homebrew. However, consider the possibility that whoever is reading your README is a novice and would like more guidance. Listing specific steps helps remove ambiguity and gets people to using your project as quickly as possible. If it only runs in a specific context like a particular programming language version or operating system or has dependencies that have to be installed manually, also add a Requirements subsection.

## Usage
Use examples liberally, and show the expected output if you can. It's helpful to have inline the smallest example of usage that you can demonstrate, while providing links to more sophisticated examples if they are too long to reasonably include in the README.

## Support
Tell people where they can go to for help. It can be any combination of an issue tracker, a chat room, an email address, etc.

## Roadmap
If you have ideas for releases in the future, it is a good idea to list them in the README.

## Contributing
State if you are open to contributions and what your requirements are for accepting them.

For people who want to make changes to your project, it's helpful to have some documentation on how to get started. Perhaps there is a script that they should run or some environment variables that they need to set. Make these steps explicit. These instructions could also be useful to your future self.

You can also document commands to lint the code or run tests. These steps help to ensure high code quality and reduce the likelihood that the changes inadvertently break something. Having instructions for running tests is especially helpful if it requires external setup, such as starting a Selenium server for testing in a browser.

## Authors and acknowledgment
Show your appreciation to those who have contributed to the project.

## License
For open source projects, say how it is licensed.

## Project status
If you have run out of energy or time for your project, put a note at the top of the README saying that development has slowed down or stopped completely. Someone may choose to fork your project or volunteer to step in as a maintainer or owner, allowing your project to keep going. You can also make an explicit request for maintainers.
=======
# ICAN Image Pipeline – State‑Aware De‑Duplication and YOLO‑Assisted Annotation

This repository contains the code I wrote for my master’s thesis at the University of Koblenz. The goal of the project is to build a practical, reproducible pipeline around a humanitarian image collection:

- Images + XMP sidecars are stored in Nextcloud and mounted into a VM.
- A Python pipeline performs SHA‑256 based de‑duplication over image **and** XMP content.
- Label Studio is used as the annotation front‑end.
- A YOLO11 model adds pre‑annotations (bounding boxes) as suggestions.

I put everything here so that other people in the group (or outside) can reuse and adapt the setup without having to reverse‑engineer my VM.

---

## 1. What this repository does

The code in this repo covers two main pieces:

1. **De‑duplication + import into Label Studio**  
   - Scans a mounted directory of images and XMP sidecars (`merged2/`).  
   - Computes SHA‑256 hashes for image bytes and XMP files and combines them.  
   - Keeps a local JSON state of what was already imported and with which hash.  
   - Generates Label Studio task JSONs with:
     - image URL,  
     - ICAn (and related) taxonomies derived from XMP,  
     - description from XMP notes,  
     - hashes for traceability.  
   - Uploads tasks in batches to a chosen Label Studio project.

2. **YOLO11 pre‑annotation for the same collection**  
   - Reads the same images from `merged2/`.  
   - Runs YOLO11 (Ultralytics) to detect common classes.  
   - Writes `.yolo.json` sidecars with bounding boxes and scores.  
   - Pushes those detections to Label Studio as model predictions, so annotators see them as suggestions.

The implementation is completely file‑based. Nothing writes back into the original Nextcloud folder; everything is derived from it and can be regenerated.

---

## 2. Directory layout

When I work locally on macOS, the project lives here:

```text
/Users/kaab/Desktop/state-aware-sync
```

On the university VM used in the thesis, it lives here:

```text
/home/kaab001/nikunj/state-aware-sync
```

Inside the project directory, you should see something like:

```text
state-aware-sync/
├── src/                      # De-dup + import pipeline
│   ├── main.py               # main entry point for de-dup pipeline
│   ├── label_studio_client.py
│   ├── nextcloud_client.py
│   ├── task_generator.py
│   ├── file_move_helpers.py
│   ├── build_sidecars_from_xmp.py
│   ├── dh_local_import.py
│   └── ...
├── yolo_pipeline/
│   ├── src/
│   │   ├── main.py           # main entry point for YOLO pipeline
│   │   ├── main.py.save
│   │   ├── label_studio_client.py
│   │   └── ...
│   ├── yolo_logs/
│   ├── yolo_nohup.log
│   └── yolo_time.log
├── logs/
│   ├── main.log              # de-dup pipeline log
│   ├── label-studio.log
│   ├── label_studio_nohup.log
│   ├── pipeline_nohup.log
│   ├── rclone_fileserver.log
│   ├── state_pipeline.log
│   └── yolo_pipeline.log
├── state_merged2.json        # de-dup state file
├── yolo_state_merged2.json   # YOLO state file
├── yolo11n.pt                # YOLO11 model weights
├── cors_server.py
├── dh_import.py
├── fix_names.py
├── logs_http.txt
├── output.log
└── README.md
```

On the VM there is **one important additional directory**:

```text
state-aware-sync/
└── merged2/       # WebDAV-mounted Nextcloud folder (read-only)
```

`merged2/` is where all JPG/PNG images and their `.xmp` sidecars live. Everything else in this repo is built around this assumption.

---

## 3. Requirements

To run the pipeline end‑to‑end, you need:

- A Linux machine or VM (macOS also works for development).
- Python 3.11+.
- Either conda or a virtual environment.
- Python packages:
  - `ultralytics` (for YOLO11)
  - `requests` (for Label Studio API calls)
- A Nextcloud (or compatible WebDAV) account with:
  - a folder containing images (`.jpg/.jpeg/.png`)
  - XMP sidecar files (`.jpg.xmp` etc.)
- A running Label Studio Community Edition instance with:
  - base URL (e.g. `http://YOUR-LS-HOST:8081`)
  - API token
  - a project configured with:
    - an image object (`<Image name="image" ... />`)
    - a `Taxonomy` control (for tags) called `tags` bound to the image
    - a `RectangleLabels` control for bounding boxes called `bbox` bound to the image

I assume basic familiarity with Label Studio and that you can create a project and fetch an API token.

---

## 4. Python environment

I use a conda environment for this. You can adapt the names and paths.

### 4.1. Create and activate the environment

```bash
cd /path/to/state-aware-sync

conda create -n ican-pipeline python=3.11 -y
conda activate ican-pipeline
```

Then install the required packages:

```bash
pip install ultralytics requests
```

You can export an environment file if you want the exact spec in version control:

```bash
conda env export > environment.yml
```

In the thesis VM I used something equivalent to:

```yaml
name: dh-pipeline
channels:
  - conda-forge
  - defaults
dependencies:
  - python=3.11
  - pip
  - pip:
      - requests
      - ultralytics
```

---

## 5. Mounting the Nextcloud image collection into `merged2/`

The project **expects** that the image collection + XMP sidecars are visible locally under:

```text
/home/USER/state-aware-sync/merged2
```

(or the equivalent path on your machine). I treat `merged2/` as read‑only and never write into it.

You can achieve this mount in different ways. Below I describe two options.

### 5.1. Option A – `davfs2` (Linux, same pattern as in the thesis)

1. Install `davfs2`:

   ```bash
   sudo apt-get update
   sudo apt-get install davfs2
   ```

2. Get the WebDAV URL for your Nextcloud account. Typically it is:

   ```text
   https://YOUR-NEXTCLOUD/remote.php/dav/files/YOUR_USERNAME/
   ```

3. In the Nextcloud web UI, browse to the folder that contains your images and XMP sidecars. Look at the URL in the browser; the part after `dir=` shows the path, e.g.:

   ```text
   ...?dir=/merged2
   ```

   or something like:

   ```text
   ...?dir=/projekte/humanitarian-images/merged2
   ```

4. On the VM, create the local mount point (once):

   ```bash
   mkdir -p /home/USER/state-aware-sync/merged2
   ```

5. Add a line to `/etc/fstab` (or use a user‑level configuration) like:

   ```text
   https://YOUR-NEXTCLOUD/remote.php/dav/files/YOUR_USERNAME/ \
     /home/USER/state-aware-sync/merged2 \
     davfs noauto,user 0 0
   ```

6. Mount the share:

   ```bash
   mount /home/USER/state-aware-sync/merged2
   ```

7. Check that you see images and XMPs:

   ```bash
   ls /home/USER/state-aware-sync/merged2 | head
   ```

At this point, the Python code can treat `merged2/` like any other directory (`os.listdir`, `glob.glob`, etc.).

### 5.2. Option B – `rclone` mount (alternative)

If you prefer `rclone` instead of `davfs2`:

1. Install rclone:

   ```bash
   sudo apt-get install rclone
   ```

2. Configure a remote:

   ```bash
   rclone config
   ```

   - `n` (new remote)  
   - name: e.g. `nextcloud_merged2`  
   - type: `webdav`  
   - URL: `https://YOUR-NEXTCLOUD/remote.php/dav/files/YOUR_USERNAME/`  
   - vendor: `nextcloud`  
   - user: `YOUR_USERNAME`  
   - pass: app password (recommended) or normal password

3. Test:

   ```bash
   rclone lsd nextcloud_merged2:
   ```

4. Mount only the relevant folder into `merged2/`:

   ```bash
   mkdir -p /home/USER/state-aware-sync/merged2

   # top-level merged2
   rclone mount nextcloud_merged2:merged2 \
     /home/USER/state-aware-sync/merged2 \
     --vfs-cache-mode full

   # or, if the folder is nested:
   # rclone mount nextcloud_merged2:"projekte/humanitarian-images/merged2" \
   #   /home/USER/state-aware-sync/merged2 \
   #   --vfs-cache-mode full
   ```

5. Verify again:

   ```bash
   ls /home/USER/state-aware-sync/merged2 | head
   ```

In my thesis code I also include a small health‑check function that refuses to run if `merged2/` is not a readable directory.

---

## 6. Label Studio configuration

Both main scripts (`src/main.py` and `yolo_pipeline/src/main.py`) expect a running Label Studio instance and a project with a particular interface.

### 6.1. Project and interface

In Label Studio, create (or reuse) a project and set up the labeling config roughly like this:

- Image tag:

  ```xml
  <Image name="image" value="$image"/>
  ```

- Taxonomy tag:

  ```xml
  <Taxonomy name="tags" toName="image">
    <!-- choices built from ICAn + 'auto' taxonomy -->
  </Taxonomy>
  ```

- RectangleLabels tag:

  ```xml
  <RectangleLabels name="bbox" toName="image">
    <Label value="person" background="#00FF00"/>
    <!-- add other labels you care about -->
  </RectangleLabels>
  ```

The exact set of labels can be adapted. What matters is the **names**:

- `name="image"`
- `name="tags"`
- `name="bbox"`

The Python code is written against these names.

### 6.2. API token and base URL

In Label Studio, create an API token (Account → API Tokens). Then, in both `src/main.py` and `yolo_pipeline/src/main.py`, set:

```python
LSBASEURL   = "http://YOUR-LS-HOST:8081"
LSPROJECTID = 22  # replace with your project ID (visible in the URL)
LSTOKEN     = "YOUR_API_TOKEN"
```

Also make sure `IMAGESDIR` points to your mounted `merged2/` path, and adjust any other paths (like `YOLOSTATEPATH`) to match your environment.

---

## 7. De‑duplication + import pipeline (`src/main.py`)

The script in `src/main.py` is the main entry point for the de‑dup / import logic.

### 7.1. What it does, in short

- Scans `IMAGESDIR` (typically `/home/USER/state-aware-sync/merged2`) for images with configured extensions.
- For each image, looks for `<image>.xmp` and:
  - parses digiKam tag lists (ICAn etc.),
  - parses ACDSee notes into a `description`,
  - computes `image_sha` (SHA‑256 of the image bytes).
- Computes `xmp_sha` for the XMP file and then:

  ```text
  combined_sha = SHA256(image_sha + xmp_sha)
  ```

- Maintains `state_merged2.json` with known hashes per filename.
- Queries Label Studio to get existing `sha256` values so it does not re‑import tasks that are already there.
- Decides for each image:
  - skip (no XMP / invalid XMP),
  - skip (content duplicate),
  - skip (already up‑to‑date in LS),
  - import as new,
  - re‑import missing task,
  - import updated image/XMP.
- Copies the image and sidecars into `localwork/annotready/`.
- Builds a Label Studio task with:
  - `data.image` set to a `local-files` URL,
  - `data.tagsNested` set to the full hierarchical taxonomy,
  - `data.sha256`, `data.imagesha256`, `data.xmpsha256`,
  - `data.description`.
- Writes one `.xmp.json` sidecar per image and batches them into Label Studio via the `/api/projects/{id}/import` endpoint.

### 7.2. How to run it

From the project root, with your environment active:

```bash
cd /home/USER/state-aware-sync
conda activate ican-pipeline  # or your env

python src/main.py
```

The script will:

- Check that `merged2/` exists and is readable.
- Scan the image collection.
- Produce logs in `logs/main.log` and on stdout.
- Update `state_merged2.json`.
- Import new / changed tasks into the configured Label Studio project.

### 7.3. Run it periodically (optional)

On the VM I eventually ran this via cron (see thesis). A typical crontab entry might look like:

```bash
crontab -e
```

```text
0 2 * * * /home/USER/miniconda3/envs/ican-pipeline/bin/python \
  /home/USER/state-aware-sync/src/main.py \
  >> /home/USER/state-aware-sync/logs/crondedup.log 2>&1
```

This runs the de‑duplication + import once per night at 02:00 and logs output to `crondedup.log`.

---

## 8. YOLO11 pre‑annotation pipeline (`yolo_pipeline/src/main.py`)

The YOLO pipeline reuses the same hashing logic and the same `merged2/` mount, but instead of creating tasks, it:

- Exports images into `yolo_images/`.
- Runs YOLO11 on them.
- Writes `.yolo.json` with detections.
- Pushes predictions to Label Studio as model suggestions.

### 8.1. Configuration

At the top of `yolo_pipeline/src/main.py` you’ll find something like:

```python
YOLOSTATEPATH = Path("/home/USER/state-aware-sync/yolo_state_merged2.json")
IMAGESDIR     = "/home/USER/state-aware-sync/merged2"
YOLOEXPORTDIR = "/home/USER/state-aware-sync/yolo_images"
YOLOPREDSDIR  = "/home/USER/state-aware-sync/yolo_preds"
YOLOMODELPATH = "/home/USER/state-aware-sync/yolo11n.pt"

LSBASEURL   = "http://YOUR-LS-HOST:8081"
LSPROJECTID = 22
LSTOKEN     = "YOUR_API_TOKEN"
```

Adjust those paths so they match your environment.

### 8.2. How to run it

From the project root:

```bash
cd /home/USER/state-aware-sync
conda activate ican-pipeline

python yolo_pipeline/src/main.py
```

What happens:

- The script checks `merged2/`.
- It loads (or creates) `yolo_state_merged2.json`.
- It enumerates images, does the same combined hash checks as the de‑dup script.
- For images that pass, it copies them into `yolo_images/` if needed.
- It runs YOLO11 via the Ultralytics API and collects non‑redundant detections.
- It writes `*.yolo.json` sidecars into `yolo_preds/`.
- It builds prediction payloads and posts them to Label Studio’s `/api/predictions` endpoint.
- It logs statistics and updates `yolo_state_merged2.json`.

### 8.3. Scheduling

Again, I used cron on the VM. Example:

```text
0 3 * * * /home/USER/miniconda3/envs/ican-pipeline/bin/python \
  /home/USER/state-aware-sync/yolo_pipeline/src/main.py \
  >> /home/USER/state-aware-sync/logs/cronyolo.log 2>&1
```

---

## 9. Logs and state

Everything the scripts do is logged. You can inspect:

- `logs/main.log` – de‑dup pipeline
- `logs/yolo_pipeline.log` – YOLO pipeline
- `logs/rclone_fileserver.log` – WebDAV / rclone related notes (if you use that)
- `logs/label-studio.log` – Label Studio related messages
- plus the cron logs if you enabled those.

Hash‑based state is stored here:

- `state_merged2.json` – de‑dup pipeline
- `yolo_state_merged2.json` – YOLO pipeline

If you ever really want to “start from scratch”, you can remove those files (carefully) and rerun, but be aware you will also remove the memory of what was already imported.

---

## 10. Reusing this project with a different dataset

To use this code on another image collection:

1. Clone the repo to your machine or VM.  
2. Mount your own image+XMP folder into `merged2/` under the project root (via WebDAV, rclone, or any other method).  
3. Set:
   - `IMAGESDIR` (both scripts) to your `merged2/` path.  
   - `LSBASEURL`, `LSPROJECTID`, and `LSTOKEN` for your Label Studio instance.  
   - Paths like `YOLOEXPORTDIR`, `YOLOPREDSDIR`, etc., if you want a different structure.  
4. Create a Label Studio project with an image object, a taxonomy, and a rectangle label set.  
5. Run `python src/main.py` once to populate Label Studio with de‑duplicated tasks.  
6. Run `python yolo_pipeline/src/main.py` to attach YOLO predictions.

That should be enough to get a working copy of what I describe in the thesis. If something goes wrong, check the logs in `logs/` first; they usually tell you exactly which step failed.
## 11. Optional: schedule periodic runs (cron)

On the VM you can run the pipelines nightly via cron:

```bash
crontab -e
```

```text
0 2 * * * /home/USER/miniconda3/envs/ican-pipeline/bin/python \
  /home/USER/state-aware-sync/src/main.py \
  >> /home/USER/state-aware-sync/logs/crondedup.log 2>&1

0 3 * * * /home/USER/miniconda3/envs/ican-pipeline/bin/python \
  /home/USER/state-aware-sync/yolo_pipeline/src/main.py \
  >> /home/USER/state-aware-sync/logs/cronyolo.log 2>&1
```
Replace `USER` and the conda env path with your actual values.
---
