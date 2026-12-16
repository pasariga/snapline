# Debian package (preview)

The package contains only Snapline's Python files, a desktop entry, and project notices. Debian 13 supplies Python, Qt for Python and Pillow; these runtimes are not redistributed. The preview uses the independent package and launcher name `snapline-preview`.

Build and inspect from the repository root:

```sh
SOURCE_DATE_EPOCH=$(git log -1 --format=%ct) \
  linux/packaging/build-deb.sh 1.7.0~preview1 dist-linux
dpkg-deb --info dist-linux/snapline-preview_1.7.0~preview1_all.deb
sha256sum dist-linux/snapline-preview_1.7.0~preview1_all.deb
```

On Debian 13, verify the project's published checksum (if using a release), install in a desktop test account and run:

```sh
sudo apt install ./dist-linux/snapline-preview_1.7.0~preview1_all.deb
snapline-preview
sudo apt remove snapline-preview
```

Uninstall does not remove exported documents. The package does not install an autostart or a service. If testing a built artifact, do not treat extraction or an offscreen test as evidence that desktop install, launch, clipboard integration, or Wayland all work.
