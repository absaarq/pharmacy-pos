#!/usr/bin/env python3
"""
license_generator.py

*** RUN THIS ONLY ON YOUR OWN COMPUTER. NEVER SEND THIS FILE, OR THE
    private_key.pem IT CREATES, TO ANY CUSTOMER OR PHARMACY. ***

This is how YOU stay in control of every copy of Pharmacy POS: you
generate one key pair for yourself (once, ever), and use it to issue
a license file for each specific pharmacy PC. Nothing here touches
the internet -- it's just signing a small text file.

FIRST-TIME SETUP (do this once, ever):
    python3 license_generator.py generate-keys

    This creates private_key.pem (KEEP SECRET, back it up somewhere
    safe like a password manager or encrypted USB drive) and
    public_key.pem. Copy public_key.pem's contents into
    licensing/public_key.py, replacing the test key, then rebuild the
    app before distributing it.

ISSUING A LICENSE FOR A PHARMACY (do this every time you sell/activate
a copy):
    1. The pharmacy runs the app once -- it will show them their
       computer's Hardware ID on an activation screen (since no
       license exists yet). They send you that ID (WhatsApp, email,
       whatever -- it's not sensitive).
    2. You run:
       python3 license_generator.py issue --hardware-id "XXXX-XXXX-XXXX-XXXX" \\
           --pharmacy "City Pharmacy" --expiry 2027-12-31

       (or --perpetual instead of --expiry for a license that never expires)
    3. This creates a license.lic file. Send that file back to them.
    4. They open the app's activation screen and click "Import License
       File", pick the .lic file you sent -- done, fully offline from
       that point on.

DEACTIVATING / TRANSFERRING OWNERSHIP:
    There's no "remote kill switch" (this is offline software, on
    purpose -- no phone-home). To move a license to a new PC, issue a
    new license.lic for the new Hardware ID and have them import it;
    the old PC's copy simply stops being useful to them once they're
    not using it. If you sell the whole business/software itself, you
    hand over private_key.pem and this script to the new owner --
    whoever holds that file can issue licenses from that point on,
    which is exactly the ownership control you asked for.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from licensing.keys import generate_keypair
from licensing.license_manager import create_license


def main():
    parser = argparse.ArgumentParser(
        description="Pharmacy POS License Generator -- OWNER USE ONLY, keep this and its keys private."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("generate-keys", help="One-time: generate your personal signing key pair.")

    issue = subparsers.add_parser("issue", help="Issue a license for one specific pharmacy PC.")
    issue.add_argument("--hardware-id", required=True, help="The Hardware ID shown on their activation screen.")
    issue.add_argument("--pharmacy", required=True, help="Pharmacy/business name, for your own records.")
    issue.add_argument("--expiry", help="License expiry date, format YYYY-MM-DD.")
    issue.add_argument("--perpetual", action="store_true", help="License that never expires.")
    issue.add_argument("--output", default="license.lic", help="Output filename (default: license.lic)")
    issue.add_argument("--private-key", default="private_key.pem", help="Path to your private key.")

    args = parser.parse_args()

    if args.command == "generate-keys":
        if os.path.exists("private_key.pem"):
            confirm = input(
                "private_key.pem already exists. Generating a new one will make it "
                "impossible to issue further valid licenses under the OLD key (already-\n"
                "activated copies keep working, but you couldn't extend/reissue them with "
                "the new key). Continue and overwrite? (yes/no): "
            )
            if confirm.strip().lower() != "yes":
                print("Cancelled -- nothing was changed.")
                return
        generate_keypair("private_key.pem", "public_key.pem")
        print("\nDone. Two files were created in this folder:")
        print("  private_key.pem  -- KEEP THIS SECRET. Back it up. Never share it, ever.")
        print("  public_key.pem   -- copy this file's contents into licensing/public_key.py")
        print("                       (replacing EMBEDDED_PUBLIC_KEY_PEM), then rebuild the app.")

    elif args.command == "issue":
        if not os.path.exists(args.private_key):
            print(f"Error: private key not found at '{args.private_key}'. "
                  f"Run 'python3 license_generator.py generate-keys' first.")
            return

        expiry = "PERPETUAL" if args.perpetual else args.expiry
        if not expiry:
            print("Error: provide either --expiry YYYY-MM-DD or --perpetual")
            return

        output_path = create_license(
            args.private_key, args.pharmacy, args.hardware_id, expiry, args.output
        )
        print(f"\nLicense issued successfully: {output_path}")
        print(f"  Pharmacy:     {args.pharmacy}")
        print(f"  Hardware ID:  {args.hardware_id.strip().upper()}")
        print(f"  Expiry:       {expiry}")
        print(f"\nSend '{output_path}' to the pharmacy. They import it on the app's "
              f"activation screen (Import License File).")


if __name__ == "__main__":
    main()
