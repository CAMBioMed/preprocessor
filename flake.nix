{
  description = "Development environment";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-26.05-darwin";

  outputs =
    { self, nixpkgs }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
        "x86_64-darwin"
        "aarch64-darwin"
      ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f system);
    in
    {
      devShells = forAllSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          # PySide6 wheels bundle Qt, but depend on these host libraries.
          # Do not add Nix Qt plugins: they may use a different Qt version.
          qtRuntimeLibraries = with pkgs; [
            stdenv.cc.cc.lib
            zlib
            zstd
            glib
            dbus
            fontconfig
            freetype
            brotli
            krb5
            openssl

            # OpenGL/EGL and direct rendering.
            libglvnd
            libdrm

            # X11/XCB platform and GL integration plugins.
            libX11
            libxcb
            libxkbcommon
            xcbutil
            xcbutilcursor
            xcbutilimage
            xcbutilkeysyms
            xcbutilrenderutil
            xcbutilwm

            # Wayland platform and EGL integration plugins.
            wayland
          ];
        in
        {
          default = pkgs.mkShell {
            packages = with pkgs; [
              # Native development tools. mise supplies uv; uv supplies Python
              # and all Python dependencies declared in pyproject.toml.
              mise
            ];

            # Keep the editor and shell happy in an interactive session.
            shellHook =
              pkgs.lib.optionalString pkgs.stdenv.isLinux ''
                export LD_LIBRARY_PATH="${pkgs.lib.makeLibraryPath qtRuntimeLibraries}''${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
              ''
              + ''
                echo ""
                echo "Development shell"
                echo "   mise    : $(mise --version 2>&1)"
                echo ""
                echo "Run 'mise install', then 'mise run sync'."
                echo ""
              '';
          };
        }
      );
    };
}
