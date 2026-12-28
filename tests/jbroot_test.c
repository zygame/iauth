// SPDX-License-Identifier: GPL-3.0-or-later
// Host test of src/jbroot.h; test_jbroot.py compiles and runs it.
#define _GNU_SOURCE  // dladdr on Linux
#include "../src/jbroot.h"

#define ROOTHIDE "/private/var/containers/Bundle/Application/.jbroot-000114514191980C"

static int failures = 0;

static void expect(const char *image, const char *env, const char *want) {
  char *got = idroid_jbroot_for(image, env);
  if (strcmp(got, want) != 0) {
    printf("image=%s env=%s: got %s, want %s\n", image ? image : "-", env ? env : "-", got, want);
    ++failures;
  }
  free(got);
}

int main(void) {
  // Where the binary is decides.
  expect(ROOTHIDE "/usr/lib/TweakInject/AuthCompat.dylib", NULL, ROOTHIDE);
  expect("/var/jb/usr/libexec/idroid-nacd", NULL, "/var/jb");
  expect("/private/var/jb/usr/libexec/idroid-nacd", "/private/var/jb", "/var/jb");
  // Elsewhere, iDroid's variable does, if it names a RootHide root and nothing below one.
  expect("/tmp/idroid-nacd", ROOTHIDE, ROOTHIDE);
  expect(NULL, ROOTHIDE, ROOTHIDE);
  expect(NULL, ROOTHIDE "/usr", "/var/jb");
  expect(NULL, "", "/var/jb");
  expect(NULL, NULL, "/var/jb");
  // Only a full 16-digit name is a root.
  expect("/a/.jbroot-123/x", NULL, "/var/jb");
  expect("/a/.jbroot-000114514191980CZ/x", NULL, "/var/jb");
  expect("/a/.jbroot-1/.jbroot-000114514191980C/x", NULL, "/a/.jbroot-1/.jbroot-000114514191980C");

  if (strcmp(idroid_jbpath("/tmp/x.log"), "/var/jb/tmp/x.log") != 0) {
    printf("idroid_jbpath: %s\n", idroid_jbpath("/tmp/x.log"));
    ++failures;
  }
  return failures != 0;
}
