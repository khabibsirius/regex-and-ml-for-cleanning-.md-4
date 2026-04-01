import config
from main import run_pipeline

if __name__ == "__main__":
    input_dir = config.get_input_dir()
    output_dir = config.get_output_dir()
    run_pipeline(input_dir, output_dir)
