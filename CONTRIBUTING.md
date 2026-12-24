# Signing the oath

Read [OATH.md](OATH.md) first. Sign it if you mean it.

You sign by adding one small file with your name in it. You don't need to know git: the first set of steps below happens entirely on GitHub's website.

## Before you start: keep your email private

Every commit carries an email address, and anyone can read it. Once your signature is merged, that address stays in the history for good. GitHub gives you a stand-in address to use instead:

1. Open [github.com/settings/emails](https://github.com/settings/emails).
2. Turn on **Keep my email addresses private**.
3. Turn on **Block command line pushes that expose my email**.

That page now shows your stand-in address. It looks like `12345678+your-username@users.noreply.github.com`. Commits you make on GitHub's website will use it automatically.

## Sign in your browser

1. Click **Fork** at the top of [this repository](https://github.com/omeyz/developers-oath), then **Create fork**. You now have your own copy.
2. In your copy, open the `signatures` folder.
3. Click **Add file**, then **Create new file**.
4. Name the file `your-username.json`, using your GitHub username exactly as your profile shows it, capital letters included.
5. Paste this in and change it to your details:

   ```json
   {
     "name": "Your Name",
     "github": "your-username",
     "oath_version": "1.1",
     "date": "2026-12-31",
     "website": "https://example.com"
   }
   ```

6. Click **Commit changes**. GitHub signs commits made on its website, so yours will be marked **Verified**.
7. Go back to the front page of your copy, click **Contribute**, then **Open pull request**, then **Create pull request**.

That's it. An automatic check looks at your file, and then I review it. The check may wait for me to start it if this is your first time contributing here.

## What goes in the file

| Field | What to write |
|---|---|
| `name` | Your name, as you want the public to see it |
| `github` | Your GitHub username, the same as the file name |
| `oath_version` | The version you are signing. Today that is `1.1` |
| `date` | The day you sign, as year-month-day |
| `website` | Optional. It must start with `https://`. If you don't want one, delete the line and the comma at the end of the line above it |

Please add nothing else. The check rejects extra fields, so this list never collects more than it needs.

## Sign from the command line

If you use git on your own computer, sign the commit with your own GPG or SSH key. GitHub explains how to [set up commit signing](https://docs.github.com/en/authentication/managing-commit-signature-verification). With an SSH key it looks like this:

```sh
git clone https://github.com/your-username/developers-oath.git
cd developers-oath
git switch -c sign-oath

git config user.email "12345678+your-username@users.noreply.github.com"
git config gpg.format ssh
git config user.signingkey ~/.ssh/id_ed25519.pub

# create signatures/your-username.json, then:
git add signatures/your-username.json
git commit -S -m "Sign the oath"
git push -u origin sign-oath
```

Two things to know:

- Add the key to GitHub as a **Signing Key** at [github.com/settings/keys](https://github.com/settings/keys). A key added only for logging in doesn't count.
- If you sign with GPG, your key has to include the `noreply` address too.

## If the check fails

Open the check from your pull request. It says what to fix, in plain words. The usual reasons:

- The file name and your username don't match exactly.
- The pull request changes something besides your own file.
- A commit isn't marked **Verified**, or it isn't linked to your GitHub account. Another commit on top won't fix that one, so start again from a new branch.
- The pull request contains a merge commit. Start again from a new branch here too.

To correct the file itself, edit it in your copy. The pull request updates on its own.

## Change your signature

Edit your own file and open a pull request the same way. When a new version of the oath comes out, your signature stays on the version you signed. If you want to sign the new one, update `oath_version` and `date`.

## Withdraw your signature

[Open an issue](https://github.com/omeyz/developers-oath/issues/new?title=Withdraw%20my%20signature) from the GitHub account you signed with, titled "Withdraw my signature". You don't have to say why. I will remove your file.

**Git history will still show it.** Removing the file takes you off the current list. It doesn't erase the past: the old commit, your pull request, and any copies other people have made will still show that you signed, along with what you wrote in the file. Please keep that in mind before you sign.

## Suggesting a change to the wording

Open an issue. Published versions never change, so an accepted suggestion would go into a new version. See [CHANGELOG.md](CHANGELOG.md).
