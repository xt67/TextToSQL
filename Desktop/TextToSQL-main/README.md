# Text to SQL Studio

A Streamlit application that converts natural language questions into SQLite queries using Google's Gemini AI. Query any database using plain English.

## Features

- **Natural Language to SQL**: Ask questions in plain English, get SQLite queries
- **Any Database**: Upload or use the built-in student database
- **Visualizations**: Bar charts, line charts, and scatter plots for results
- **CSV Export**: Download query results as CSV
- **BMW Design**: Clean, professional UI with sharp angular aesthetics
- **Security**: Read-only queries only (no data modification)

## Demo

![Text to SQL Studio](https://via.placeholder.com/800x400?text=Text+to+SQL+Studio+Screenshot)

## Requirements

```
Python 3.10+
streamlit
google-genai
python-dotenv
pandas
altair
```

## Installation

1. **Clone or download** this repository

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Get a Gemini API key**:
   - Go to [Google AI Studio](https://makersuite.google.com/app/apikey)
   - Create an API key

4. **Set environment variable** (optional):
   Create a `.env` file:
   ```
   GOOGLE_API_KEY=your_api_key_here
   ```

   Or paste it in the app sidebar.

## Usage

1. **Run the app**:
   ```bash
   streamlit run app.py
   ```

2. **Open in browser**: `http://localhost:8501`

3. **Select database**:
   - Use the built-in `student.db`, OR
   - Upload your own SQLite database

4. **Ask questions**:
   - "Show all students with marks above 90"
   - "What is the average marks by program?"
   - "List courses with most enrollments"

5. **Visualize results**:
   - Select chart type (Bar, Line, Scatter)
   - Choose X and Y axes

## Sample Questions

Try these with the default student database:

| Question | SQL Generated |
|----------|--------------|
| Show all students | `SELECT * FROM students` |
| Students with marks > 90 | `SELECT * FROM students WHERE marks > 90` |
| Average marks by program | `SELECT program, AVG(marks) FROM students GROUP BY program` |
| Total enrollments per course | `SELECT c.course_name, COUNT(*) FROM enrollments e JOIN courses c ON e.course_id = c.course_id GROUP BY c.course_name` |

## Project Structure

```
TextToSQL/
├── app.py              # Main Streamlit application
├── database.py         # Sample database initialization
├── student.db          # Sample SQLite database
├── requirements.txt   # Python dependencies
├── DESIGN.md          # Design system specification
├── README.md          # This file
└── tests/
    └── test_app.py     # Unit tests
```

## Architecture

- **Frontend**: Streamlit with custom BMW-inspired CSS
- **Backend**: Python with SQLite
- **AI**: Google Gemini 2.0 Flash (free tier)
- **Visualization**: Altair charts

## Security

- Only `SELECT` and `WITH` (CTE) queries allowed
- Foreign key enforcement enabled
- No database modification possible

## Technical Details

- **Database**: Auto-generates schema from any SQLite database
- **LLM**: Uses Gemini 2.0 Flash for SQL generation
- **Error Handling**: Validates SQL before execution
- **CSV Export**: Full result set downloadable

## License

MIT License

## Author

Created for college data science project demonstration.

## Acknowledgments

- Design inspired by BMW CI2020
- Built with Streamlit
- Powered by Google Gemini AI