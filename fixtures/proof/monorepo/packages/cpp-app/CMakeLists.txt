cmake_minimum_required(VERSION 3.20)
project(mono_cpp LANGUAGES CXX)
add_subdirectory(sublib)
add_executable(app main.cpp)
