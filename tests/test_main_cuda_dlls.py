import os
import sys
import types

import main


def _fake_nvidia(monkeypatch, paths, file_attr=None):
    module = types.ModuleType('nvidia')
    module.__path__ = paths
    if file_attr is not None:
        module.__file__ = file_attr
    monkeypatch.setitem(sys.modules, 'nvidia', module)
    monkeypatch.setenv('PATH', 'base')


def test_namespace_package_has_no_file_attribute(tmp_path, monkeypatch):
    bin_dir = tmp_path / 'cublas' / 'bin'
    bin_dir.mkdir(parents=True)
    added = []
    monkeypatch.setattr(os, 'add_dll_directory', added.append)
    _fake_nvidia(monkeypatch, [str(tmp_path)], file_attr=None)

    main._setup_cuda_dlls()

    assert os.environ['PATH'] == f'{bin_dir}{os.pathsep}base'
    assert added == [str(bin_dir)]


def test_namespace_package_without_file_attribute_at_all(tmp_path, monkeypatch):
    bin_dir = tmp_path / 'cudnn' / 'bin'
    bin_dir.mkdir(parents=True)
    added = []
    monkeypatch.setattr(os, 'add_dll_directory', added.append)
    _fake_nvidia(monkeypatch, [str(tmp_path)])

    main._setup_cuda_dlls()

    assert added == [str(bin_dir)]


def test_no_paths_does_not_crash(monkeypatch):
    _fake_nvidia(monkeypatch, [])

    main._setup_cuda_dlls()

    assert os.environ['PATH'] == 'base'


def test_package_without_bin_dir_is_skipped(tmp_path, monkeypatch):
    (tmp_path / 'cublas' / 'lib').mkdir(parents=True)
    added = []
    monkeypatch.setattr(os, 'add_dll_directory', added.append)
    _fake_nvidia(monkeypatch, [str(tmp_path)], file_attr=str(tmp_path / '__init__.py'))

    main._setup_cuda_dlls()

    assert os.environ['PATH'] == 'base'
    assert not added


def test_regular_package_still_works(tmp_path, monkeypatch):
    bin_dir = tmp_path / 'cublas' / 'bin'
    bin_dir.mkdir(parents=True)
    added = []
    monkeypatch.setattr(os, 'add_dll_directory', added.append)
    _fake_nvidia(monkeypatch, [str(tmp_path)], file_attr=str(tmp_path / '__init__.py'))

    main._setup_cuda_dlls()

    assert added == [str(bin_dir)]
