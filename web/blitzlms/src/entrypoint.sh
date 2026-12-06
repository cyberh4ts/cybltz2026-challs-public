#!/bin/bash
set -e

# Give each instance its own SSH identity on first boot, kept across restarts.
# A build-time key would be identical in every team's container, so stealing one
# team's id_rsa (the intended web-stage loot) would open all of them. Generating
# on *first boot only* (keys live in the container's writable layer) also means a
# restart doesn't rotate the host key or invalidate an already-stolen id_rsa.
# The package's build-time host keys are removed in the Dockerfile, so
# ssh-keygen -A creates fresh ones here; on a restart they already exist and are
# left alone.
ssh-keygen -A >/dev/null
install -d -m 700 -o blitz -g blitz /home/blitz/.ssh
# Gate on authorized_keys (the last file written) so an interrupted first boot
# that left only a partial id_rsa is redone cleanly rather than skipped.
if [ ! -f /home/blitz/.ssh/authorized_keys ]; then
  rm -f /home/blitz/.ssh/id_rsa /home/blitz/.ssh/id_rsa.pub /home/blitz/.ssh/authorized_keys.tmp
  ssh-keygen -t rsa -b 2048 -N '' -f /home/blitz/.ssh/id_rsa -C 'blitz@blitzlms' >/dev/null
  # Publish the sentinel atomically so an interrupted copy can't leave a partial
  # authorized_keys that the next boot would mistake for completed provisioning.
  cp /home/blitz/.ssh/id_rsa.pub /home/blitz/.ssh/authorized_keys.tmp
  mv /home/blitz/.ssh/authorized_keys.tmp /home/blitz/.ssh/authorized_keys
fi
# Re-asserted every boot so a crash mid-provisioning can't leave bad modes.
chmod 600 /home/blitz/.ssh/id_rsa /home/blitz/.ssh/authorized_keys
chmod 644 /home/blitz/.ssh/id_rsa.pub
chown -R blitz:blitz /home/blitz/.ssh

# Install the two flags from the read-only Compose mounts. They are kept out of
# the image (CONTRIBUTING.md: never bake the flag in) and placed here at boot
# with the ownership each stage needs: the user flag readable by blitz, the root
# flag only by root. A missing mount aborts the boot rather than running a
# flagless box.
install -o blitz -g blitz -m 600 /run/flags/user.txt /home/blitz/flag.txt
install -o root -g root -m 600 /run/flags/root.txt /root/flag.txt

/usr/sbin/sshd
exec runuser -u blitz -- bash -lc 'cd /app && exec node_modules/.bin/next start -p 3000 -H 0.0.0.0'
