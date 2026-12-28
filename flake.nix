{
  description = "Apply and update several copier templates in one project";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-26.11";
  };

  outputs =
    { self, nixpkgs, ... }:
    let
      systems = [ "x86_64-linux" ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
      pythonPackages = ps: [
        ps.click
        ps.pyyaml
        ps.questionary
      ];
      # What the script and the templates' own tasks call.
      runtimeTools =
        pkgs: with pkgs; [
          copier
          git
          jq
          just
          uv
        ];
    in
    {
      packages = forAllSystems (pkgs: {
        default =
          let
            python = pkgs.python3.withPackages pythonPackages;
            src = pkgs.lib.fileset.toSource {
              root = ./.;
              fileset = pkgs.lib.fileset.unions [
                ./composer
                ./templates.py
                ./templates.toml
              ];
            };
          in
          pkgs.writeShellApplication {
            name = "templates";
            runtimeInputs = runtimeTools pkgs;
            text = ''
              exec ${python}/bin/python ${src}/templates.py "$@"
            '';
          };
      });

      apps = forAllSystems (pkgs: {
        default = {
          type = "app";
          program = "${self.packages.${pkgs.stdenv.hostPlatform.system}.default}/bin/templates";
          meta.description = "Apply and update several copier templates in one project";
        };
      });

      devShells = forAllSystems (pkgs: {
        default = pkgs.mkShell {
          packages = runtimeTools pkgs ++ [
            pkgs.gh
            pkgs.ruff
            pkgs.ty
            (pkgs.python3.withPackages (
              ps:
              pythonPackages ps
              ++ [
                ps.pytest
                ps.pytest-xdist
              ]
            ))
          ];
        };
      });
    };
}
