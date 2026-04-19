# Password Reset Guide for Label Studio (Community Edition)

This document explains **exactly** how to reset a user’s password on the
Label Studio Community Edition instance running on your server.

It is written so that an administrator (you, or your professor) can
follow it step by step without guessing.

---

## 0. Context and Users on This Server

Label Studio Community Edition is running on the server `ascia`
under the Linux user
infrastructure).

The known Label Studio user accounts on this instance are:

- `dietrich.paulus@gmail.com`
- `kaab001@uni-koblenz.de`
- `kfisches@uni-koblenz.de`
- `marialebeda@uni-koblenz.de`
- `paulus@uni-koblenz.de`

In this guide we will **reset the password for**:

```text
paulus@uni-koblenz.de
```

You can repeat the same steps for any of the other users by
substituting the email address.

---

## 1. Log In to the Server via SSH

From your local machine, open a terminal and connect to the server where
Label Studio is running. For example:

```bash
ssh kaab001@ascia
```

Adjust the hostname if necessary (e.g. `ascia.uni-koblenz.de`), but the
user should be `kaab001`.

After a successful login, you should see a prompt similar to:

```bash
(base) kaab001@ascia:~$
```

The `(base)` indicates the base conda or virtualenv environment. This is
normal.

---

## 2. Go to the Project Directory (Optional but Recommended)

The thesis code and related scripts live in:

```bash
/home/kaab001/nikunj/state-aware-sync
```

Change to this directory so that all commands are issued from a known
location:

```bash
cd /home/kaab001/nikunj/state-aware-sync
pwd
# should print: /home/kaab001/nikunj/state-aware-sync
```
---

## 3. Activate the Label Studio Environment (If Needed)

### 3.1. Check if `label-studio` is Already Available

Run:

```bash
label-studio --help
```

- If you see a usage message with commands like `start`, `init`,
  `reset_password`, then the CLI is already available in the current
  environment.  
- If you get `command not found`, you need to activate the environment
  where Label Studio was installed.

### 3.2. Activate a Virtual Environment (Example)

If Label Studio was installed into a virtual environment called `venv`
inside `state-aware-sync`, activate it as follows:

```bash
cd /home/kaab001/nikunj/state-aware-sync
source venv/bin/activate
```

Your prompt should now look something like:

```bash
(venv) kaab001@ascia:~/nikunj/state-aware-sync$
```

Check again that `label-studio` is available:

```bash
label-studio --version
```

If this prints a version (for example `1.x.x`), you are in the correct
environment.

> If you use a conda environment (e.g. `conda activate label-studio`)
> instead of `venv`, activate that here. The important part is that
> `label-studio` is on your PATH.

---

## 4. Verify the Label Studio CLI

Before changing anything, verify the CLI is working:

```bash
label-studio --help
```

You should see output similar to:

```text
Usage: label-studio [OPTIONS] COMMAND [ARGS]...

Options:
  --version  Show the version and exit.
  --help     Show this message and exit.

Commands:
  init
  start
  reset_password
  ...
```

If you see this, you are ready to reset a password.

---

## 5. Reset the Password for `paulus@uni-koblenz.de`

Label Studio CE provides a dedicated CLI command `reset_password`.

There are **two safe ways** to use it:

### 5.1. Interactive Reset (Recommended)

This method does *not* expose the new password in shell history.

Run:

```bash
label-studio reset_password --username paulus@uni-koblenz.de
```

You will be prompted:

```text
Enter new password:
Confirm password:
```

- Type the new password at the first prompt. Nothing may be shown on
  screen (no `*` characters); this is normal.
- Type the same password again at the second prompt.

If the command succeeds, it will print a confirmation message such as:

```text
Password for user "paulus@uni-koblenz.de" has been successfully reset.
```

The user can now log in using the new password.

### 5.2. Non-Interactive Reset (Password on the Command Line)

This is less secure because the password may be stored in shell history,
but it can be useful in scripts or automation.

Run:

```bash
label-studio reset_password \
  --username paulus@uni-koblenz.de \
  --password "NewSecurePassword123!"
```

Replace `"NewSecurePassword123!"` with the actual desired password.

After the command finishes, the password will be set to that value.
---

## 6. Verify That the New Password Works

1. Open a web browser on your local machine.

2. Navigate to your Label Studio URL (adapt the host/port to your
   setup). For example:

   ```text
   http://141.26.157.209:8081
   ```

3. Click **Log in** (or similar, depending on your LS version).

4. Use:

   - **Email:** `paulus@uni-koblenz.de`  
   - **Password:** the new password you set in step 5.

5. Click **Sign in**.

If the login is successful, the password reset is complete.

---

## 7. Resetting Passwords for Other Users

You can repeat the exact same steps for any other account on this
Label Studio instance by changing only the email in the command.

Available emails on this server:

- `dietrich.paulus@gmail.com`
- `kaab001@uni-koblenz.de`
- `kfisches@uni-koblenz.de`
- `marialebeda@uni-koblenz.de`
- `paulus@uni-koblenz.de`
- `kaabrustam@gmail.com`


Example (interactive) for another user:

```bash
label-studio reset_password --username marialebeda@uni-koblenz.de
```


---

## 8. Troubleshooting

### 8.1. “User not found” or similar error

If you get an error that the user does not exist:

- Double-check the email address (spelling, domain).  
- Verify that the user account really exists in this Label Studio
  instance (check the web UI under **Account / Users** if you have
  admin access).

If the user was created via API or if multiple instances of LS exist on
the same server, make sure you are targeting the correct instance (right
environment, right database).

### 8.2. No access to the server

Password reset via CLI requires shell access to the server. If you do
not have SSH access, ask the system administrator (who can log in as
`kaab001` or root) to run the commands in this document.

---

## 9. Quick Summary for `paulus@uni-koblenz.de`

For future reference, the minimal steps are:

```bash
# 1) SSH to server
ssh kaab001@ascia #for example

# 2) (Optional) Go to project folder and activate env
cd /home/kaab001/nikunj/state-aware-sync
source venv/bin/activate   # if you use a venv

# 3) Reset password interactively
label-studio reset_password --username paulus@uni-koblenz.de

# 4) Log in via browser with the new password
```

