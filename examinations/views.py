
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import render, get_object_or_404, redirect
from django.db import transaction
from django.views.decorators.http import require_POST

from .models import Quiz, Question, Option, Course
from .forms import QuizForm
from .docx_import import parse_docx


@login_required
def quiz_create(request, course_id):
    course = get_object_or_404(
        Course,
        pk=course_id,
        created_by=request.user
    )

    form = QuizForm(request.POST or None)

    form.fields["course"].queryset = Course.objects.filter(
        created_by=request.user
    )

    form.fields["course"].initial = course

    if form.is_valid():
        quiz = form.save(commit=False)
        quiz.course = course
        quiz.save()

        messages.success(request, "Quiz created successfully.")

        return redirect("quiz_manage", pk=quiz.pk)

    return render(request, "shared/form.html", {
        "form": form,
        "heading": f"Create Quiz - {course}",
        "course": course
    })


@login_required
def quiz_manage(request, pk):
    quiz = get_object_or_404(
        Quiz,
        pk=pk,
        course__created_by=request.user
    )

    return render(
        request,
        "coordinator/quiz_manage.html",
        {"quiz": quiz}
    )


@login_required
def quiz_edit(request, pk):
    quiz = get_object_or_404(
        Quiz,
        pk=pk,
        course__created_by=request.user
    )

    form = QuizForm(request.POST or None, instance=quiz)

    form.fields["course"].queryset = Course.objects.filter(
        created_by=request.user
    )

    if form.is_valid():
        form.save()

        messages.success(request, "Quiz updated successfully.")

        return redirect("quiz_manage", pk=pk)

    return render(request, "shared/form.html", {
        "form": form,
        "heading": "Edit Quiz"
    })


@login_required
def docx_upload(request, pk):
    quiz = get_object_or_404(
        Quiz,
        pk=pk,
        course__created_by=request.user
    )

    if request.method == "POST" and request.FILES.get("docx_file"):
        f = request.FILES["docx_file"]

        if not f.name.lower().endswith(".docx"):
            messages.error(request, "Upload a .docx file.")
            return redirect("docx_upload", pk=pk)

        try:
            request.session["docx_preview"] = parse_docx(f)
            request.session["docx_quiz_id"] = quiz.id

        except Exception:
            messages.error(
                request,
                "Unable to read this document. Please check the DOCX file."
            )
            return redirect("docx_upload", pk=pk)

        return redirect("docx_preview", pk=pk)

    return render(
        request,
        "coordinator/docx_upload.html",
        {"quiz": quiz}
    )


@login_required
def docx_preview(request, pk):
    quiz = get_object_or_404(
        Quiz,
        pk=pk,
        course__created_by=request.user
    )

    data = request.session.get("docx_preview", [])

    if request.session.get("docx_quiz_id") != quiz.id:
        data = []

    if request.method == "POST" and data:

        with transaction.atomic():

            for item in data:
                q = Question.objects.create(
                    quiz=quiz,
                    text=item["text"],
                    position=quiz.questions.count() + 1
                )

                for option in item["options"]:
                    Option.objects.create(
                        question=q,
                        label=option["label"],
                        text=option["text"],
                        is_correct=(
                            option["label"] == item["answer"]
                        )
                    )

        request.session.pop("docx_preview", None)
        request.session.pop("docx_quiz_id", None)

        messages.success(
            request,
            "Questions imported. Review them before publishing the quiz."
        )

        return redirect("quiz_manage", pk=pk)

    return render(
        request,
        "coordinator/docx_preview.html",
        {
            "quiz": quiz,
            "questions": data
        }
    )


def quiz_detail(request, code, slug):
    quiz = get_object_or_404(
        Quiz,
        code=code,
        slug=slug,
        is_published=True
    )

    return render(
        request,
        "students/quiz_detail.html",
        {
            "quiz": quiz,
            "open": quiz.is_open
        }
    )


@login_required
def question_create(request, quiz_id):
    quiz = get_object_or_404(
        Quiz,
        pk=quiz_id,
        course__created_by=request.user
    )

    if request.method == "POST":

        question_text = request.POST.get("text", "").strip()
        marks = request.POST.get("marks", 1)

        if not question_text:
            messages.error(request, "Enter the question.")
            return redirect("question_create", quiz_id=quiz.id)

        try:
            marks = int(marks)

            if marks < 1:
                raise ValueError

        except (ValueError, TypeError):
            messages.error(request, "Enter valid question marks.")
            return redirect("question_create", quiz_id=quiz.id)

        labels = ["A", "B", "C", "D"]

        options = {
            label: request.POST.get(
                f"option_{label}", ""
            ).strip()
            for label in labels
        }

        correct_answer = request.POST.get("correct_answer")

        if not all(options.values()):
            messages.error(request, "Fill in all four options.")
            return redirect("question_create", quiz_id=quiz.id)

        if correct_answer not in labels:
            messages.error(request, "Select the correct answer.")
            return redirect("question_create", quiz_id=quiz.id)

        with transaction.atomic():

            question = Question.objects.create(
                quiz=quiz,
                text=question_text,
                marks=marks,
                position=quiz.questions.count() + 1
            )

            for label in labels:
                Option.objects.create(
                    question=question,
                    label=label,
                    text=options[label],
                    is_correct=(label == correct_answer)
                )

        messages.success(request, "Question added successfully.")

        return redirect("quiz_manage", pk=quiz.id)

    return render(
        request,
        "coordinator/question_form.html",
        {"quiz": quiz}
    )


@login_required
def question_list(request, quiz_id):
    quiz = get_object_or_404(
        Quiz,
        pk=quiz_id,
        course__created_by=request.user
    )

    questions = quiz.questions.prefetch_related("options").all()

    return render(
        request,
        "coordinator/question_list.html",
        {
            "quiz": quiz,
            "questions": questions
        }
    )


@login_required
def question_edit(request, quiz_id, question_id):
    quiz = get_object_or_404(
        Quiz,
        pk=quiz_id,
        course__created_by=request.user
    )

    question = get_object_or_404(
        Question,
        pk=question_id,
        quiz=quiz
    )

    if request.method == "POST":

        text = request.POST.get("text", "").strip()
        marks = request.POST.get("marks", "1")
        correct_answer = request.POST.get("correct_answer")

        labels = ["A", "B", "C", "D"]

        options = {
            label: request.POST.get(
                f"option_{label}", ""
            ).strip()
            for label in labels
        }

        try:
            marks = int(marks)

            if marks < 1:
                raise ValueError

        except (ValueError, TypeError):
            messages.error(request, "Enter valid question marks.")

            return redirect(
                "question_edit",
                quiz_id=quiz.id,
                question_id=question.id
            )

        if (
            not text
            or not all(options.values())
            or correct_answer not in labels
        ):
            messages.error(
                request,
                "Complete all question fields and select the correct answer."
            )

            return redirect(
                "question_edit",
                quiz_id=quiz.id,
                question_id=question.id
            )

        with transaction.atomic():

            question.text = text
            question.marks = marks
            question.save()

            for label in labels:
                Option.objects.update_or_create(
                    question=question,
                    label=label,
                    defaults={
                        "text": options[label],
                        "is_correct": label == correct_answer
                    }
                )

        messages.success(request, "Question updated successfully.")

        return redirect("question_list", quiz_id=quiz.id)

    return render(
        request,
        "coordinator/question_edit.html",
        {
            "quiz": quiz,
            "question": question
        }
    )


@login_required
@require_POST
def question_delete(request, quiz_id, question_id):
    quiz = get_object_or_404(
        Quiz,
        pk=quiz_id,
        course__created_by=request.user
    )

    question = get_object_or_404(
        Question,
        pk=question_id,
        quiz=quiz
    )

    question.delete()

    messages.success(request, "Question deleted successfully.")

    return redirect("question_list", quiz_id=quiz.id)
