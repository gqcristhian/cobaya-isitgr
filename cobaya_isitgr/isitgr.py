from __future__ import annotations

import os
import platform

from cobaya.theories.camb import CAMB as CAMBTheory
from cobaya.component import ComponentNotInstalledError, load_external_module
from cobaya.tools import VersionCheckError


class ISiTGR(CAMBTheory):
    file_base_name = "isitgr"

    # you can keep CAMB's min version logic or set your own
    _min_camb_version = "1.5.0"  # or your isitgr python pkg version floor

    def initialize(self):
        # --- only replace the import step ---
        try:
            install_path = self.get_path(self.packages_path) if self.packages_path else None
            min_version = None if self.ignore_obsolete else self._min_camb_version
            self.camb = load_external_module(
                "isitgr",
                path=self.path,
                install_path=install_path,
                min_version=min_version,
                get_import_path=self.get_import_path,
                logger=self.log,
                not_installed_level="debug",
            )
        except VersionCheckError as excpt:
            raise VersionCheckError(str(excpt) + " Set ignore_obsolete: True if needed.")
        except ComponentNotInstalledError as excpt:
            raise ComponentNotInstalledError(
                self.log,
                f"Could not find ISiTGR: {excpt}. Ensure `isitgr` is importable.",
            )

        # --- now run the *rest* of CAMB.initialize() post-import setup ---
        # We can call BoltzmannBase.initialize() and then paste the small post-import setup.
        super(CAMBTheory, self).initialize()  # calls BoltzmannBase.initialize()

        self.extra_attrs = {"Want_CMB": False, "Want_cl_2D_array": False, "WantCls": False}
        self.derived_extra = []
        self.needs_perts = False
        self.limber = False
        self.non_linear_sources = False
        self.non_linear_pk = False
        self._base_params = None
        self._needs_lensing_cross = False
        self._sigmaR_z_indices = {}

        # reuse CAMBTheory logic for setting initial power/nonlin param extraction
        if self.external_primordial_pk:
            self.extra_args["initial_power_model"] = self.camb.initialpower.SplinedInitialPower
            self.initial_power_args, self.power_params = {}, []
        else:
            power_spectrum = self.camb.CAMBparams.make_class_named(
                self.extra_args.get("initial_power_model", self.camb.initialpower.InitialPowerLaw),
                self.camb.initialpower.InitialPower,
            )
            self.initial_power_args, self.power_params = self._extract_params(power_spectrum.set_params)

        nonlin = self.camb.CAMBparams.make_class_named(
            self.extra_args.get("non_linear_model", self.camb.nonlinear.Halofit),
            self.camb.nonlinear.NonLinearModel,
        )
        self.nonlin_args, self.nonlin_params = self._extract_params(nonlin.set_params)

        from cobaya.tools import str_to_list
        self.requires = str_to_list(getattr(self, "requires", []))
        self._transfer_requires = [p for p in self.requires if p not in self.get_can_support_params()]
        self.requires = [p for p in self.requires if p not in self._transfer_requires]

    @staticmethod
    def get_import_path(path: str) -> str:
        lib_fname = "isitgrdll.dll" if platform.system() == "Windows" else "isitgrlib.so"
        if not os.path.isfile(os.path.realpath(os.path.join(path, "isitgr", lib_fname))):
            raise FileNotFoundError(f"Could not find compiled ISiTGR library {lib_fname} in {path}.")
        return path

