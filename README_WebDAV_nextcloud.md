# Nextcloud / WebDAV Mount for `merged2`

The relevant project folder on the VM is:

```bash
/home/kaab001/nikunj/state-aware-sync
```

An rclone remote named **`nextcloud_merged2`** is already configured and the local directory:

```bash
/home/kaab001/nikunj/state-aware-sync/merged2
```

is used as the **mount point**.

---

## 1. Existing rclone WebDAV Remote

On the VM (user `kaab001`), `rclone config` shows:

```text
Name             Type
====             ====
nextcloud_merged2   webdav
```

Remote details:

- **type:** `webdav`
- **url:**  
  `https://cloud.uni-koblenz.de/remote.php/dav/files/marialebeda@uni-koblenz.de`
- **vendor:** `nextcloud`
- **user:** `marialebeda@uni-koblenz.de`
- **pass:** encrypted app password (stored in rclone config)

So the WebDAV **base URL** is:

```text
https://cloud.uni-koblenz.de/remote.php/dav/files/marialebeda@uni-koblenz.de
```

If the app password ever needs to be changed, run:

```bash
rclone config
# e -> select nextcloud_merged2
# update 'pass' with the new app password
```

You can test the remote root with:

```bash
rclone lsd nextcloud_merged2:
```

which should list top-level Nextcloud folders (e.g. `backup`, `dfg`, `projekte`, etc.).

---

## 2. Locating the Image Folder in Nextcloud

As (`marialebeda@uni-koblenz.de`):

1. Log in to:

   ```text
   https://cloud.uni-koblenz.de
   ```

2. Open the **Files** app.

3. Browse to the folder that contains the images for the thesis, for example:

   ```text
   /merged2
   ```

   or a nested path such as:

   ```text
   /projekte/humanitarian-images/merged2
   ```

4. When you are inside this folder and see the images, copy the URL from the browser address bar, e.g.:

   ```text
   https://cloud.uni-koblenz.de/apps/files/files/142222263?dir=/merged2
   ```

5. The important part is the value after `dir=`:

   ```text
   /merged2
   ```

   or, for a nested folder:

   ```text
   /projekte/humanitarian-images/merged2
   ```

We call this the **Nextcloud path** of the image folder (without the leading slash):

```text
NEXTCLOUD_PATH = merged2
# or e.g. projekte/humanitarian-images/merged2
```

The WebDAV path is then:

```text
https://cloud.uni-koblenz.de/remote.php/dav/files/marialebeda@uni-koblenz.de/NEXTCLOUD_PATH
```

---

## 3. Mounting the Image Folder on the VM

All commands below run as user `kaab001` on the VM.

### 3.1. Confirm the current mount

From the project directory:

```bash
cd /home/kaab001/nikunj/state-aware-sync
findmnt merged2
```

If you see an entry like:

```text
/home/kaab001/nikunj/state-aware-sync/merged2 nextcloud_merged2: fuse.rclone ...
```

then `merged2/` is already mounted from `nextcloud_merged2:` and you do **not** need to change the mount point.

You can also check:

```bash
ls merged2 | head
```

to see a preview of the remote files visible through the mount.

### 3.2. Test the remote folder path

Using the `NEXTCLOUD_PATH` from section 2 (without leading slash), you can test it directly via rclone, **without touching the mount**:

```bash
rclone ls nextcloud_merged2:merged2 | head
# or, if nested:
rclone ls nextcloud_merged2:"projekte/humanitarian-images/merged2" | head
```

If this shows the expected image files, you have the correct path.

### 3.3. Remounting after a reboot (if needed)

If the VM is rebooted, the rclone mount will disappear. To remount the folder onto the existing `merged2` directory, run (choose the correct `NEXTCLOUD_PATH`):

**Example A – remote folder is `/merged2`:**

```bash
rclone mount nextcloud_merged2:merged2 \
  /home/kaab001/nikunj/state-aware-sync/merged2 \
  --vfs-cache-mode full
```

**Example B – remote folder is `/projekte/humanitarian-images/merged2`:**

```bash
rclone mount nextcloud_merged2:"projekte/humanitarian-images/merged2" \
  /home/kaab001/nikunj/state-aware-sync/merged2 \
  --vfs-cache-mode full
```

Note:

- The local directory `merged2/` already exists and is reused as the mount point.
- There is **no need to create or delete** this folder; only the mount is started/stopped.

To unmount:

```bash
fusermount -u /home/kaab001/nikunj/state-aware-sync/merged2
# or
umount /home/kaab001/nikunj/state-aware-sync/merged2
```

---

## 4. Use in the Thesis Pipeline

The thesis code uses:

```python
IMAGESDIR = "/home/kaab001/nikunj/state-aware-sync/merged2"
```

as the image input directory. Because `merged2/` is an rclone WebDAV mount:

- The pipeline can treat images and XMP sidecars as local files.
- Hashing, de-duplication, YOLO detection, and Label Studio import all operate on the Nextcloud-backed folder, without any manual copying.

As long as `rclone mount` is active and the correct `NEXTCLOUD_PATH` is used, new images uploaded to that Nextcloud folder will appear in `merged2/` and will be picked up by the next pipeline run.